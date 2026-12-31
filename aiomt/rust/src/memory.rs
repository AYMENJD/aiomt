//! Memory use on glibc. Each glibc thread frees into its own arena, and the arenas keep megabytes each once a process has
//! handled large buffers. A process that opens and closes translators would hold on to memory it no longer uses. Here
//! blocks of 64 KiB and more (model weights, scratch buffers) are mapped on their own. Medium blocks are reused
//! while a translator works and handed back by `trim`, large ones return to the system the moment they are freed. Only
//! this extension's memory is affected: the allocator settings of the host process stay as they are.

/// Give free memory back to the system. Called after loading and after closing a translator.
pub fn trim() {
    #[cfg(all(target_os = "linux", target_env = "gnu"))]
    {
        glibc::release();
        // SAFETY: callable from any thread at any time.
        unsafe {
            libc::malloc_trim(0);
        }
    }
}

#[cfg(all(target_os = "linux", target_env = "gnu"))]
mod glibc {
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        ptr::{copy_nonoverlapping, null_mut},
        sync::Mutex,
    };

    struct Allocator;

    #[global_allocator]
    static ALLOCATOR: Allocator = Allocator;

    /// Medium blocks are rounded up to one of these sizes: 64, 128, 256, 512 and 1024 KiB.
    const SMALLEST: usize = 1 << 16;
    const CLASSES: usize = 5;
    /// Free blocks kept of each size.
    const KEPT: usize = 16;

    /// Free blocks of one size. Each holds the address of the next in its first bytes.
    struct Free {
        first: usize,
        count: usize,
    }

    static FREE: [Mutex<Free>; CLASSES] =
        [const { Mutex::new(Free { first: 0, count: 0 }) }; CLASSES];

    #[derive(Clone, Copy, PartialEq)]
    enum Kind {
        Small,
        Medium(usize),
        Large,
    }

    impl Kind {
        /// Decided by the layout alone, so freeing agrees with allocating.
        fn of(size: usize, align: usize) -> Self {
            if size < SMALLEST || align > 4096 {
                Self::Small
            } else {
                let class = size.div_ceil(SMALLEST).next_power_of_two().ilog2() as usize;
                if class < CLASSES {
                    Self::Medium(class)
                } else {
                    Self::Large
                }
            }
        }
    }

    fn map(size: usize) -> *mut u8 {
        // SAFETY: a new private mapping, no existing memory is involved.
        let block = unsafe {
            libc::mmap(
                null_mut(),
                size,
                libc::PROT_READ | libc::PROT_WRITE,
                libc::MAP_PRIVATE | libc::MAP_ANONYMOUS,
                -1,
                0,
            )
        };
        if block == libc::MAP_FAILED {
            null_mut()
        } else {
            block.cast()
        }
    }

    /// Take a free block. When another thread holds the list, or held it during a fork, the caller maps a new one.
    fn take(class: usize) -> Option<*mut u8> {
        let mut free = FREE[class].try_lock().ok()?;
        if free.first == 0 {
            return None;
        }
        let block = free.first as *mut u8;
        // SAFETY: blocks on the list are free, mapped, and start with the address of the next.
        free.first = unsafe { block.cast::<usize>().read() };
        free.count -= 1;
        Some(block)
    }

    fn keep(class: usize, block: *mut u8) -> bool {
        let Ok(mut free) = FREE[class].try_lock() else {
            return false;
        };
        if free.count == KEPT {
            return false;
        }
        // SAFETY: the block was just freed, is page-aligned and larger than an address.
        unsafe { block.cast::<usize>().write(free.first) };
        free.first = block as usize;
        free.count += 1;
        true
    }

    pub fn release() {
        for class in 0..CLASSES {
            while let Some(block) = take(class) {
                // SAFETY: free blocks of this class are mappings of exactly this size.
                unsafe { libc::munmap(block.cast(), SMALLEST << class) };
            }
        }
    }

    // SAFETY: small blocks go to `System`, the others to page-aligned private mappings, told apart by their layout.
    unsafe impl GlobalAlloc for Allocator {
        unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
            match Kind::of(layout.size(), layout.align()) {
                Kind::Small => unsafe { System.alloc(layout) },
                Kind::Medium(class) => take(class).unwrap_or_else(|| map(SMALLEST << class)),
                Kind::Large => map(layout.size()),
            }
        }

        unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
            match Kind::of(layout.size(), layout.align()) {
                Kind::Small => unsafe { System.alloc_zeroed(layout) },
                Kind::Medium(class) => match take(class) {
                    Some(block) => {
                        unsafe { block.write_bytes(0, layout.size()) };
                        block
                    }
                    None => map(SMALLEST << class), // new mappings are zero
                },
                Kind::Large => map(layout.size()),
            }
        }

        unsafe fn dealloc(&self, block: *mut u8, layout: Layout) {
            match Kind::of(layout.size(), layout.align()) {
                Kind::Small => unsafe { System.dealloc(block, layout) },
                Kind::Medium(class) => {
                    if !keep(class, block) {
                        unsafe { libc::munmap(block.cast(), SMALLEST << class) };
                    }
                }
                Kind::Large => {
                    unsafe { libc::munmap(block.cast(), layout.size()) };
                }
            }
        }

        unsafe fn realloc(&self, block: *mut u8, layout: Layout, size: usize) -> *mut u8 {
            let kinds = (
                Kind::of(layout.size(), layout.align()),
                Kind::of(size, layout.align()),
            );
            match kinds {
                (Kind::Small, Kind::Small) => unsafe { System.realloc(block, layout, size) },
                (Kind::Medium(old), Kind::Medium(new)) if old == new => block,
                (Kind::Large, Kind::Large) => {
                    let moved = unsafe {
                        libc::mremap(block.cast(), layout.size(), size, libc::MREMAP_MAYMOVE)
                    };
                    if moved == libc::MAP_FAILED {
                        null_mut()
                    } else {
                        moved.cast()
                    }
                }
                _ => {
                    // SAFETY: the caller guarantees `size` is valid for this alignment.
                    let new = unsafe {
                        self.alloc(Layout::from_size_align_unchecked(size, layout.align()))
                    };
                    if !new.is_null() {
                        unsafe {
                            copy_nonoverlapping(block, new, layout.size().min(size));
                            self.dealloc(block, layout);
                        }
                    }
                    new
                }
            }
        }
    }

    #[cfg(test)]
    mod tests {
        use super::Kind;

        #[test]
        fn sizes_pick_their_kind() {
            for (size, kind) in [
                (100, Kind::Small),
                ((1 << 16) - 1, Kind::Small),
                (1 << 16, Kind::Medium(0)),
                ((1 << 16) + 1, Kind::Medium(1)),
                (1 << 20, Kind::Medium(4)),
                ((1 << 20) + 1, Kind::Large),
            ] {
                assert!(Kind::of(size, 8) == kind, "{size}");
            }
        }

        #[test]
        fn blocks_keep_their_contents_across_sizes() {
            let run = || {
                let mut bytes: Vec<u8> = Vec::new();
                for size in [
                    100,
                    70_000,
                    90_000,
                    1 << 19,
                    1 << 20,
                    5 << 20,
                    3 << 20,
                    1 << 18,
                    2 << 20,
                ] {
                    let kept = bytes.len().min(size);
                    bytes.truncate(size);
                    bytes.shrink_to_fit();
                    bytes.reserve_exact(size - bytes.len());
                    assert!(bytes.iter().enumerate().all(|(i, x)| *x == (i % 251) as u8));
                    bytes.extend((kept..size).map(|i| (i % 251) as u8));
                }
            };
            std::thread::scope(|scope| {
                for _ in 0..8 {
                    scope.spawn(|| (0..20).for_each(|_| run()));
                }
            });
            for size in [100, 70_000, 1 << 19, 3 << 20] {
                drop(vec![7_u8; size]);
                assert!(vec![0_u8; size].iter().all(|x| *x == 0));
            }
            crate::memory::trim();
        }
    }
}
