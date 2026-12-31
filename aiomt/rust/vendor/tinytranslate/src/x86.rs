//! x86-64 kernels, selected at run time: SSE4.1, AVX2 + FMA + F16C, AVX-VNNI and AVX-512 VNNI.
//!
//! The packed weights are the same as for every other architecture. The products use unsigned
//! weights and signed activations, the order that `pmaddubsw` and `vpdpbusd` want. The weight
//! offset then becomes a constant times the sum of one activation group, which is computed once
//! per row and shared by all outputs:
//!
//!   - 4 bit: `w + 8` is the nibble with its top bit flipped.
//!   - 2 bit: a table gives `w + M`. Without VNNI, `w + M = (M - B) * code + (3B - M) * (code >> 1)`,
//!     and both sums of a whole group fit 16 bits.
//!
//! Every level gives the same integers as the portable code.
use core::arch::x86_64::*;
use core::mem::MaybeUninit;
use core::sync::atomic::{AtomicU8, Ordering};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
#[repr(u8)]
pub(super) enum Level {
    Portable = 1,
    Sse,
    Avx2,
    Vnni,
    Avx512,
}

const LEVELS: [Level; 5] = [Level::Portable, Level::Sse, Level::Avx2, Level::Vnni, Level::Avx512];

fn supported(level: Level) -> bool {
    match level {
        Level::Portable => true,
        Level::Sse => is_x86_feature_detected!("ssse3") && is_x86_feature_detected!("sse4.1"),
        Level::Avx2 => {
            is_x86_feature_detected!("avx2") && is_x86_feature_detected!("fma") && is_x86_feature_detected!("f16c")
        }
        Level::Vnni => supported(Level::Avx2) && is_x86_feature_detected!("avxvnni"),
        Level::Avx512 => {
            supported(Level::Avx2)
                && is_x86_feature_detected!("avx512f")
                && is_x86_feature_detected!("avx512bw")
                && is_x86_feature_detected!("avx512vl")
                && is_x86_feature_detected!("avx512vnni")
        }
    }
}

fn detect() -> Level {
    let limit = match std::env::var("TINYTRANSLATE_KERNEL").as_deref() {
        Ok("f32" | "scalar") => Level::Portable,
        Ok("sse") => Level::Sse,
        Ok("avx2") => Level::Avx2,
        Ok("avxvnni") => Level::Vnni,
        _ => Level::Avx512,
    };
    LEVELS.into_iter().rev().find(|&l| l <= limit && supported(l)).unwrap_or(Level::Portable)
}

#[inline(always)]
pub(super) fn level() -> Level {
    static LEVEL: AtomicU8 = AtomicU8::new(0);
    #[cold]
    fn init() -> Level {
        let l = detect();
        LEVEL.store(l as u8, Ordering::Relaxed);
        l
    }
    match LEVEL.load(Ordering::Relaxed) {
        0 => init(),
        n => LEVELS[n as usize - 1],
    }
}

/// Whether any kernel of this file can run.
#[inline(always)]
pub(super) fn on() -> bool {
    level() != Level::Portable
}

/// Name of the selected instruction set.
pub(super) fn name() -> &'static str {
    match level() {
        Level::Portable => "portable",
        Level::Sse => "sse4.1",
        Level::Avx2 => "avx2",
        Level::Vnni => "avx-vnni",
        Level::Avx512 => "avx512-vnni",
    }
}

// ============================================================================
// Vectors
// ============================================================================

/// The operations that the generic kernels need, for 4 or 8 lanes.
/// Everything is inlined into a function that enables the instruction set.
trait Simd: Copy {
    const N: usize;
    type I: Copy;

    unsafe fn load(p: *const f32) -> Self;
    unsafe fn store(self, p: *mut f32);
    unsafe fn load16(p: *const u16) -> Self;
    unsafe fn store16(self, p: *mut u16);
    unsafe fn splat(x: f32) -> Self;
    unsafe fn add(self, o: Self) -> Self;
    unsafe fn sub(self, o: Self) -> Self;
    unsafe fn mul(self, o: Self) -> Self;
    unsafe fn div(self, o: Self) -> Self;
    unsafe fn max(self, o: Self) -> Self;
    unsafe fn min(self, o: Self) -> Self;
    unsafe fn abs(self) -> Self;
    unsafe fn floor(self) -> Self;
    /// `self * b + c`
    unsafe fn mul_add(self, b: Self, c: Self) -> Self;
    /// `2^self` for whole numbers.
    unsafe fn pow2(self) -> Self;
    unsafe fn any_ge(self, o: Self) -> bool;
    unsafe fn hsum4(v: [Self; 4]) -> __m128;
    /// Rounds four vectors to bytes.
    unsafe fn store_i8(v: [Self; 4], p: *mut i8);

    unsafe fn iload(p: *const u8) -> Self::I;
    unsafe fn isplat8(x: i8) -> Self::I;
    unsafe fn isplat16(x: i16) -> Self::I;
    unsafe fn isplat32(x: i32) -> Self::I;
    /// Repeats four activations.
    unsafe fn iquad(p: *const i8) -> Self::I;
    unsafe fn iand(a: Self::I, b: Self::I) -> Self::I;
    unsafe fn ixor(a: Self::I, b: Self::I) -> Self::I;
    unsafe fn ishr16<const S: i32>(a: Self::I) -> Self::I;
    unsafe fn ishl32<const S: i32>(a: Self::I) -> Self::I;
    unsafe fn iadd16(a: Self::I, b: Self::I) -> Self::I;
    unsafe fn iadd32(a: Self::I, b: Self::I) -> Self::I;
    /// `u8 * i8` pairs, added to 16 bits.
    unsafe fn imaddubs(a: Self::I, b: Self::I) -> Self::I;
    /// `i16 * i16` pairs, added to 32 bits.
    unsafe fn imadd(a: Self::I, b: Self::I) -> Self::I;
    unsafe fn to_f32(a: Self::I) -> Self;
}

impl Simd for __m256 {
    const N: usize = 8;
    type I = __m256i;

    #[inline(always)]
    unsafe fn load(p: *const f32) -> Self {
        _mm256_loadu_ps(p)
    }
    #[inline(always)]
    unsafe fn store(self, p: *mut f32) {
        _mm256_storeu_ps(p, self)
    }
    #[inline(always)]
    unsafe fn load16(p: *const u16) -> Self {
        _mm256_cvtph_ps(_mm_loadu_si128(p.cast()))
    }
    #[inline(always)]
    unsafe fn store16(self, p: *mut u16) {
        // Saturates like `f32_to_f16`.
        let v = self.min(Self::splat(65504.0)).max(Self::splat(-65504.0));
        _mm_storeu_si128(p.cast(), _mm256_cvtps_ph::<{ _MM_FROUND_TO_NEAREST_INT }>(v))
    }
    #[inline(always)]
    unsafe fn splat(x: f32) -> Self {
        _mm256_set1_ps(x)
    }
    #[inline(always)]
    unsafe fn add(self, o: Self) -> Self {
        _mm256_add_ps(self, o)
    }
    #[inline(always)]
    unsafe fn sub(self, o: Self) -> Self {
        _mm256_sub_ps(self, o)
    }
    #[inline(always)]
    unsafe fn mul(self, o: Self) -> Self {
        _mm256_mul_ps(self, o)
    }
    #[inline(always)]
    unsafe fn div(self, o: Self) -> Self {
        _mm256_div_ps(self, o)
    }
    #[inline(always)]
    unsafe fn max(self, o: Self) -> Self {
        _mm256_max_ps(self, o)
    }
    #[inline(always)]
    unsafe fn min(self, o: Self) -> Self {
        _mm256_min_ps(self, o)
    }
    #[inline(always)]
    unsafe fn abs(self) -> Self {
        _mm256_andnot_ps(_mm256_set1_ps(-0.0), self)
    }
    #[inline(always)]
    unsafe fn floor(self) -> Self {
        _mm256_floor_ps(self)
    }
    #[inline(always)]
    unsafe fn mul_add(self, b: Self, c: Self) -> Self {
        _mm256_fmadd_ps(self, b, c)
    }
    #[inline(always)]
    unsafe fn pow2(self) -> Self {
        let e = _mm256_add_epi32(_mm256_cvtps_epi32(self), _mm256_set1_epi32(127));
        _mm256_castsi256_ps(_mm256_slli_epi32::<23>(e))
    }
    #[inline(always)]
    unsafe fn any_ge(self, o: Self) -> bool {
        _mm256_movemask_ps(_mm256_cmp_ps::<_CMP_GE_OQ>(self, o)) != 0
    }
    #[inline(always)]
    unsafe fn hsum4(v: [Self; 4]) -> __m128 {
        let s = _mm256_hadd_ps(_mm256_hadd_ps(v[0], v[1]), _mm256_hadd_ps(v[2], v[3]));
        _mm_add_ps(_mm256_castps256_ps128(s), _mm256_extractf128_ps::<1>(s))
    }
    #[inline(always)]
    unsafe fn store_i8(v: [Self; 4], p: *mut i8) {
        let a = _mm256_packs_epi32(_mm256_cvtps_epi32(v[0]), _mm256_cvtps_epi32(v[1]));
        let b = _mm256_packs_epi32(_mm256_cvtps_epi32(v[2]), _mm256_cvtps_epi32(v[3]));
        let order = _mm256_setr_epi32(0, 4, 1, 5, 2, 6, 3, 7);
        _mm256_storeu_si256(p.cast(), _mm256_permutevar8x32_epi32(_mm256_packs_epi16(a, b), order))
    }

    #[inline(always)]
    unsafe fn iload(p: *const u8) -> __m256i {
        _mm256_loadu_si256(p.cast())
    }
    #[inline(always)]
    unsafe fn isplat8(x: i8) -> __m256i {
        _mm256_set1_epi8(x)
    }
    #[inline(always)]
    unsafe fn isplat16(x: i16) -> __m256i {
        _mm256_set1_epi16(x)
    }
    #[inline(always)]
    unsafe fn isplat32(x: i32) -> __m256i {
        _mm256_set1_epi32(x)
    }
    #[inline(always)]
    unsafe fn iquad(p: *const i8) -> __m256i {
        _mm256_set1_epi32(p.cast::<i32>().read_unaligned())
    }
    #[inline(always)]
    unsafe fn iand(a: __m256i, b: __m256i) -> __m256i {
        _mm256_and_si256(a, b)
    }
    #[inline(always)]
    unsafe fn ixor(a: __m256i, b: __m256i) -> __m256i {
        _mm256_xor_si256(a, b)
    }
    #[inline(always)]
    unsafe fn ishr16<const S: i32>(a: __m256i) -> __m256i {
        _mm256_srli_epi16::<S>(a)
    }
    #[inline(always)]
    unsafe fn ishl32<const S: i32>(a: __m256i) -> __m256i {
        _mm256_slli_epi32::<S>(a)
    }
    #[inline(always)]
    unsafe fn iadd16(a: __m256i, b: __m256i) -> __m256i {
        _mm256_add_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn iadd32(a: __m256i, b: __m256i) -> __m256i {
        _mm256_add_epi32(a, b)
    }
    #[inline(always)]
    unsafe fn imaddubs(a: __m256i, b: __m256i) -> __m256i {
        _mm256_maddubs_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn imadd(a: __m256i, b: __m256i) -> __m256i {
        _mm256_madd_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn to_f32(a: __m256i) -> Self {
        _mm256_cvtepi32_ps(a)
    }
}

impl Simd for __m128 {
    const N: usize = 4;
    type I = __m128i;

    #[inline(always)]
    unsafe fn load(p: *const f32) -> Self {
        _mm_loadu_ps(p)
    }
    #[inline(always)]
    unsafe fn store(self, p: *mut f32) {
        _mm_storeu_ps(p, self)
    }
    #[inline(always)]
    unsafe fn load16(p: *const u16) -> Self {
        // Moves the bits in place, then scales by 2^112. This is exact for subnormal numbers too.
        let h = _mm_cvtepu16_epi32(_mm_loadl_epi64(p.cast()));
        let magnitude = _mm_slli_epi32::<13>(_mm_and_si128(h, _mm_set1_epi32(0x7fff)));
        let sign = _mm_slli_epi32::<16>(_mm_and_si128(h, _mm_set1_epi32(0x8000)));
        let scaled = _mm_mul_ps(_mm_castsi128_ps(magnitude), _mm_castsi128_ps(_mm_set1_epi32(0x7780_0000)));
        _mm_or_ps(scaled, _mm_castsi128_ps(sign))
    }
    #[inline(always)]
    unsafe fn store16(self, p: *mut u16) {
        let mut v = [0.0f32; 4];
        _mm_storeu_ps(v.as_mut_ptr(), self);
        for (i, x) in v.into_iter().enumerate() {
            *p.add(i) = super::f32_to_f16(x);
        }
    }
    #[inline(always)]
    unsafe fn splat(x: f32) -> Self {
        _mm_set1_ps(x)
    }
    #[inline(always)]
    unsafe fn add(self, o: Self) -> Self {
        _mm_add_ps(self, o)
    }
    #[inline(always)]
    unsafe fn sub(self, o: Self) -> Self {
        _mm_sub_ps(self, o)
    }
    #[inline(always)]
    unsafe fn mul(self, o: Self) -> Self {
        _mm_mul_ps(self, o)
    }
    #[inline(always)]
    unsafe fn div(self, o: Self) -> Self {
        _mm_div_ps(self, o)
    }
    #[inline(always)]
    unsafe fn max(self, o: Self) -> Self {
        _mm_max_ps(self, o)
    }
    #[inline(always)]
    unsafe fn min(self, o: Self) -> Self {
        _mm_min_ps(self, o)
    }
    #[inline(always)]
    unsafe fn abs(self) -> Self {
        _mm_andnot_ps(_mm_set1_ps(-0.0), self)
    }
    #[inline(always)]
    unsafe fn floor(self) -> Self {
        _mm_floor_ps(self)
    }
    #[inline(always)]
    unsafe fn mul_add(self, b: Self, c: Self) -> Self {
        _mm_add_ps(_mm_mul_ps(self, b), c)
    }
    #[inline(always)]
    unsafe fn pow2(self) -> Self {
        let e = _mm_add_epi32(_mm_cvtps_epi32(self), _mm_set1_epi32(127));
        _mm_castsi128_ps(_mm_slli_epi32::<23>(e))
    }
    #[inline(always)]
    unsafe fn any_ge(self, o: Self) -> bool {
        _mm_movemask_ps(_mm_cmpge_ps(self, o)) != 0
    }
    #[inline(always)]
    unsafe fn hsum4(v: [Self; 4]) -> __m128 {
        let [mut a, mut b, mut c, mut d] = v;
        _MM_TRANSPOSE4_PS(&mut a, &mut b, &mut c, &mut d);
        _mm_add_ps(_mm_add_ps(a, b), _mm_add_ps(c, d))
    }
    #[inline(always)]
    unsafe fn store_i8(v: [Self; 4], p: *mut i8) {
        let a = _mm_packs_epi32(_mm_cvtps_epi32(v[0]), _mm_cvtps_epi32(v[1]));
        let b = _mm_packs_epi32(_mm_cvtps_epi32(v[2]), _mm_cvtps_epi32(v[3]));
        _mm_storeu_si128(p.cast(), _mm_packs_epi16(a, b))
    }

    #[inline(always)]
    unsafe fn iload(p: *const u8) -> __m128i {
        _mm_loadu_si128(p.cast())
    }
    #[inline(always)]
    unsafe fn isplat8(x: i8) -> __m128i {
        _mm_set1_epi8(x)
    }
    #[inline(always)]
    unsafe fn isplat16(x: i16) -> __m128i {
        _mm_set1_epi16(x)
    }
    #[inline(always)]
    unsafe fn isplat32(x: i32) -> __m128i {
        _mm_set1_epi32(x)
    }
    #[inline(always)]
    unsafe fn iquad(p: *const i8) -> __m128i {
        _mm_set1_epi32(p.cast::<i32>().read_unaligned())
    }
    #[inline(always)]
    unsafe fn iand(a: __m128i, b: __m128i) -> __m128i {
        _mm_and_si128(a, b)
    }
    #[inline(always)]
    unsafe fn ixor(a: __m128i, b: __m128i) -> __m128i {
        _mm_xor_si128(a, b)
    }
    #[inline(always)]
    unsafe fn ishr16<const S: i32>(a: __m128i) -> __m128i {
        _mm_srli_epi16::<S>(a)
    }
    #[inline(always)]
    unsafe fn ishl32<const S: i32>(a: __m128i) -> __m128i {
        _mm_slli_epi32::<S>(a)
    }
    #[inline(always)]
    unsafe fn iadd16(a: __m128i, b: __m128i) -> __m128i {
        _mm_add_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn iadd32(a: __m128i, b: __m128i) -> __m128i {
        _mm_add_epi32(a, b)
    }
    #[inline(always)]
    unsafe fn imaddubs(a: __m128i, b: __m128i) -> __m128i {
        _mm_maddubs_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn imadd(a: __m128i, b: __m128i) -> __m128i {
        _mm_madd_epi16(a, b)
    }
    #[inline(always)]
    unsafe fn to_f32(a: __m128i) -> Self {
        _mm_cvtepi32_ps(a)
    }
}

#[inline(always)]
unsafe fn hsum<V: Simd>(a: V, b: V, c: V, d: V) -> f32 {
    let z = V::splat(0.0);
    _mm_cvtss_f32(V::hsum4([a.add(b).add(c.add(d)), z, z, z]))
}

#[inline(always)]
unsafe fn hmax<V: Simd>(v: V) -> f32 {
    let mut lanes = [0.0f32; 8];
    v.store(lanes.as_mut_ptr());
    lanes[..V::N].iter().fold(f32::NEG_INFINITY, |a, &b| if b > a { b } else { a })
}

/// The polynomial of `fast_exp`.
#[inline(always)]
unsafe fn exp<V: Simd>(x: V) -> V {
    let t = x.mul(V::splat(core::f32::consts::LOG2_E)).min(V::splat(126.0)).max(V::splat(-126.0));
    let i = t.floor();
    let f = t.sub(i);
    let mut p = V::splat(0.001_879_318_6);
    for c in [0.008_990_995, 0.055_818_677, 0.240_159_27, 0.693_151_7, 1.0] {
        p = p.mul_add(f, V::splat(c));
    }
    i.pow2().mul(p)
}

/// Defines a safe function that runs the generic kernel with the best vectors.
macro_rules! kernels {
    ($($(#[$doc:meta])* fn $name:ident $(<$(const $c:ident: $ct:ty),+>)? ($($arg:ident: $ty:ty),* $(,)?) $(-> $ret:ty)? = $kernel:ident;)*) => {$(
        $(#[$doc])*
        #[allow(clippy::too_many_arguments)]
        #[inline(always)]
        pub(super) fn $name $(<$(const $c: $ct),+>)? ($($arg: $ty),*) $(-> $ret)? {
            #[target_feature(enable = "avx2,fma,f16c")]
            unsafe fn avx2 $(<$(const $c: $ct),+>)? ($($arg: $ty),*) $(-> $ret)? {
                $kernel::<__m256 $($(, $c)+)?>($($arg),*)
            }
            #[target_feature(enable = "ssse3,sse4.1")]
            unsafe fn sse $(<$(const $c: $ct),+>)? ($($arg: $ty),*) $(-> $ret)? {
                $kernel::<__m128 $($(, $c)+)?>($($arg),*)
            }
            debug_assert!(on());
            // SAFETY: callers check `on()`, so the CPU has at least SSE4.1, and `level` only
            // returns a higher level after checking its features. The kernels check their slices.
            unsafe {
                if level() >= Level::Avx2 { avx2 $(::<$($c),+>)? ($($arg),*) } else { sse $(::<$($c),+>)? ($($arg),*) }
            }
        }
    )*};
}

kernels! {
    fn sum_sq(x: &[f32]) -> f32 = sum_sq_v;
    /// `x += r`, returns the sum of squares.
    fn add_sum_sq(x: &mut [f32], r: &[f32]) -> f32 = add_sum_sq_v;
    fn absmax(x: &[f32]) -> f32 = absmax_v;
    fn dot(a: &[f32], b: &[f32]) -> f32 = dot_v;
    fn dot_f16(a: &[f32], b: &[u16]) -> f32 = dot_f16_v;
    fn axpy(dst: &mut [f32], src: &[f32], w: f32) = axpy_v;
    /// `out = x * inv * weight`
    fn scale_mul(x: &[f32], weight: &[f32], inv: f32, out: &mut [f32]) = scale_mul_v;
    fn scale_mul_inplace(x: &mut [f32], weight: &[f32], inv: f32) = scale_mul_inplace_v;
    fn to_f16(src: &[f32], dst: &mut [u16]) = to_f16_v;
    fn from_f16(src: &[u16], dst: &mut [f32]) = from_f16_v;
    /// Normalizes one head (without weights when `inv` is 1), rotates it and stores it as FP16.
    fn rope_f16(head: &[f32], weight: Option<&[f32]>, inv: f32, cos: &[f32], sin: &[f32], dst: &mut [u16]) = rope_f16_v;
    fn rope(head: &mut [f32], weight: Option<&[f32]>, inv: f32, cos: &[f32], sin: &[f32]) = rope_v;
    fn silu(x: &mut [f32]) = silu_v;
    /// `gate = silu(gate) * up`, returns the largest magnitude.
    fn silu_mul_absmax(gate: &mut [f32], up: &[f32]) -> f32 = silu_mul_absmax_v;
    fn softmax(x: &mut [f32]) = softmax_v;
    fn quant8(x: &[f32], inv: f32, out: &mut [i8]) = quant8_v;
    /// Quantizes a row in groups of `g`, each with its own scale.
    fn quantize_row(x: &[f32], g: usize, q: &mut [i8], sa: &mut [f32]) = quantize_row_v;
    /// The same for `x * inv * weight`.
    fn norm_quantize_row(x: &[f32], inv: f32, weight: &[f32], g: usize, q: &mut [i8], sa: &mut [f32]) = norm_quantize_row_v;
    /// Attention of `Q` queries over one FP16 key and value head.
    fn attention<const Q: usize>(q: [&[f32]; Q], k: &[u16], v: &[u16], len: usize, hd: usize, scale: f32, out: [&mut [f32]; Q]) = attention_v;
    /// `out[r][j0..j1] = a[r] * w[j0..j1]^T` for FP16 weights.
    fn dense(w: &[u16], n: usize, k: usize, a: &[f32], m: usize, j0: usize, j1: usize, out: &mut [f32]) = dense_v;
    /// Largest value, the sum of `exp(x - largest)`, and the largest value of each block of 16.
    fn max_blocks(x: &[f32], blocks: &mut [f32]) -> f32 = max_blocks_v;
    fn sum_exp(x: &[f32], max: f32, blocks: &[f32]) -> f64 = sum_exp_v;
}

#[inline(always)]
unsafe fn absmax_v<V: Simd>(x: &[f32]) -> f32 {
    let whole = x.len() - x.len() % V::N;
    let mut m = V::splat(0.0);
    for i in (0..whole).step_by(V::N) {
        m = m.max(V::load(x.as_ptr().add(i)).abs());
    }
    x[whole..].iter().fold(hmax(m), |m, v| m.max(v.abs()))
}

#[inline(always)]
unsafe fn sum_sq_v<V: Simd>(x: &[f32]) -> f32 {
    dot_v::<V>(x, x)
}

#[inline(always)]
unsafe fn dot_v<V: Simd>(a: &[f32], b: &[f32]) -> f32 {
    let n = a.len().min(b.len());
    let whole = n - n % (4 * V::N);
    let mut s = [V::splat(0.0); 4];
    for i in (0..whole).step_by(4 * V::N) {
        for (l, s) in s.iter_mut().enumerate() {
            let o = i + l * V::N;
            *s = V::load(a.as_ptr().add(o)).mul_add(V::load(b.as_ptr().add(o)), *s);
        }
    }
    let mut sum = hsum(s[0], s[1], s[2], s[3]);
    for i in whole..n {
        sum += a[i] * b[i];
    }
    sum
}

#[inline(always)]
unsafe fn dot_f16_v<V: Simd>(a: &[f32], b: &[u16]) -> f32 {
    let n = a.len().min(b.len());
    let whole = n - n % (4 * V::N);
    let mut s = [V::splat(0.0); 4];
    for i in (0..whole).step_by(4 * V::N) {
        for (l, s) in s.iter_mut().enumerate() {
            let o = i + l * V::N;
            *s = V::load16(b.as_ptr().add(o)).mul_add(V::load(a.as_ptr().add(o)), *s);
        }
    }
    let mut sum = hsum(s[0], s[1], s[2], s[3]);
    for i in whole..n {
        sum += a[i] * super::f16_to_f32(b[i]);
    }
    sum
}

#[inline(always)]
unsafe fn add_sum_sq_v<V: Simd>(x: &mut [f32], r: &[f32]) -> f32 {
    let n = x.len().min(r.len());
    let whole = n - n % (4 * V::N);
    let mut s = [V::splat(0.0); 4];
    for i in (0..whole).step_by(4 * V::N) {
        for (l, s) in s.iter_mut().enumerate() {
            let p = x.as_mut_ptr().add(i + l * V::N);
            let v = V::load(p).add(V::load(r.as_ptr().add(i + l * V::N)));
            v.store(p);
            *s = v.mul_add(v, *s);
        }
    }
    let mut sum = hsum(s[0], s[1], s[2], s[3]);
    for i in whole..n {
        x[i] += r[i];
        sum += x[i] * x[i];
    }
    sum
}

#[inline(always)]
unsafe fn axpy_v<V: Simd>(dst: &mut [f32], src: &[f32], w: f32) {
    let n = dst.len().min(src.len());
    let whole = n - n % V::N;
    let vw = V::splat(w);
    for i in (0..whole).step_by(V::N) {
        let p = dst.as_mut_ptr().add(i);
        V::load(src.as_ptr().add(i)).mul_add(vw, V::load(p)).store(p);
    }
    for i in whole..n {
        dst[i] += w * src[i];
    }
}

#[inline(always)]
unsafe fn scale_mul_ptr<V: Simd>(x: *const f32, weight: &[f32], inv: f32, out: *mut f32, n: usize) {
    assert!(weight.len() >= n);
    let whole = n - n % V::N;
    let vi = V::splat(inv);
    for i in (0..whole).step_by(V::N) {
        V::load(x.add(i)).mul(vi).mul(V::load(weight.as_ptr().add(i))).store(out.add(i));
    }
    for i in whole..n {
        *out.add(i) = *x.add(i) * inv * weight[i];
    }
}

#[inline(always)]
unsafe fn scale_mul_v<V: Simd>(x: &[f32], weight: &[f32], inv: f32, out: &mut [f32]) {
    assert!(out.len() >= x.len());
    scale_mul_ptr::<V>(x.as_ptr(), weight, inv, out.as_mut_ptr(), x.len());
}

#[inline(always)]
unsafe fn scale_mul_inplace_v<V: Simd>(x: &mut [f32], weight: &[f32], inv: f32) {
    let p = x.as_mut_ptr();
    scale_mul_ptr::<V>(p, weight, inv, p, x.len());
}

#[inline(always)]
unsafe fn to_f16_v<V: Simd>(src: &[f32], dst: &mut [u16]) {
    let n = src.len().min(dst.len());
    let whole = n - n % V::N;
    for i in (0..whole).step_by(V::N) {
        V::load(src.as_ptr().add(i)).store16(dst.as_mut_ptr().add(i));
    }
    for i in whole..n {
        dst[i] = super::f32_to_f16(src[i]);
    }
}

#[inline(always)]
unsafe fn from_f16_v<V: Simd>(src: &[u16], dst: &mut [f32]) {
    let n = src.len().min(dst.len());
    let whole = n - n % V::N;
    for i in (0..whole).step_by(V::N) {
        V::load16(src.as_ptr().add(i)).store(dst.as_mut_ptr().add(i));
    }
    for i in whole..n {
        dst[i] = super::f16_to_f32(src[i]);
    }
}

/// One step of the rotation: `(a * cos - b * sin, b * cos + a * sin)`.
#[inline(always)]
unsafe fn rotate<V: Simd>(p: *const f32, half: usize, i: usize, weight: Option<&[f32]>, inv: V, cos: &[f32], sin: &[f32]) -> (V, V) {
    let (mut a, mut b) = (V::load(p.add(i)), V::load(p.add(half + i)));
    if let Some(w) = weight {
        a = a.mul(inv).mul(V::load(w.as_ptr().add(i)));
        b = b.mul(inv).mul(V::load(w.as_ptr().add(half + i)));
    }
    let (c, s) = (V::load(cos.as_ptr().add(i)), V::load(sin.as_ptr().add(i)));
    (a.mul(c).sub(b.mul(s)), b.mul_add(c, a.mul(s)))
}

/// Halves that are no multiple of the vector length use the portable code.
#[inline(always)]
pub(super) fn rope_fits(head: usize) -> bool {
    head % 16 == 0
}

#[inline(always)]
unsafe fn rope_f16_v<V: Simd>(head: &[f32], weight: Option<&[f32]>, inv: f32, cos: &[f32], sin: &[f32], dst: &mut [u16]) {
    let half = head.len() / 2;
    assert!(rope_fits(head.len()) && cos.len() >= half && sin.len() >= half && dst.len() >= head.len());
    assert!(weight.is_none_or(|w| w.len() >= head.len()));
    let vi = V::splat(inv);
    for i in (0..half).step_by(V::N) {
        let (a, b) = rotate::<V>(head.as_ptr(), half, i, weight, vi, cos, sin);
        a.store16(dst.as_mut_ptr().add(i));
        b.store16(dst.as_mut_ptr().add(half + i));
    }
}

#[inline(always)]
unsafe fn rope_v<V: Simd>(head: &mut [f32], weight: Option<&[f32]>, inv: f32, cos: &[f32], sin: &[f32]) {
    let half = head.len() / 2;
    assert!(rope_fits(head.len()) && cos.len() >= half && sin.len() >= half);
    assert!(weight.is_none_or(|w| w.len() >= head.len()));
    let vi = V::splat(inv);
    let p = head.as_mut_ptr();
    for i in (0..half).step_by(V::N) {
        let (a, b) = rotate::<V>(p, half, i, weight, vi, cos, sin);
        a.store(p.add(i));
        b.store(p.add(half + i));
    }
}

#[inline(always)]
unsafe fn silu_one<V: Simd>(x: V) -> V {
    x.div(V::splat(1.0).add(exp(V::splat(0.0).sub(x))))
}

#[inline(always)]
unsafe fn silu_v<V: Simd>(x: &mut [f32]) {
    let whole = x.len() - x.len() % V::N;
    for i in (0..whole).step_by(V::N) {
        let p = x.as_mut_ptr().add(i);
        silu_one(V::load(p)).store(p);
    }
    for v in &mut x[whole..] {
        *v /= 1.0 + super::fast_exp(-*v);
    }
}

#[inline(always)]
unsafe fn silu_mul_absmax_v<V: Simd>(gate: &mut [f32], up: &[f32]) -> f32 {
    let n = gate.len().min(up.len());
    let whole = n - n % V::N;
    let mut m = V::splat(0.0);
    for i in (0..whole).step_by(V::N) {
        let p = gate.as_mut_ptr().add(i);
        let y = silu_one(V::load(p)).mul(V::load(up.as_ptr().add(i)));
        y.store(p);
        m = m.max(y.abs());
    }
    let mut mx = hmax(m).max(0.0);
    for i in whole..n {
        let y = gate[i] / (1.0 + super::fast_exp(-gate[i])) * up[i];
        gate[i] = y;
        mx = mx.max(y.abs());
    }
    mx
}

#[inline(always)]
unsafe fn softmax_v<V: Simd>(x: &mut [f32]) {
    let n = x.len();
    let whole = n - n % V::N;
    let mut m = V::splat(f32::NEG_INFINITY);
    for i in (0..whole).step_by(V::N) {
        m = m.max(V::load(x.as_ptr().add(i)));
    }
    let mx = x[whole..].iter().fold(hmax(m), |a, &b| if b > a { b } else { a });
    let vm = V::splat(mx);
    // Far below the largest score, a weight cannot change the result.
    let floor = V::splat(mx - 20.0);
    let mut s = V::splat(0.0);
    for i in (0..whole).step_by(V::N) {
        let p = x.as_mut_ptr().add(i);
        let v = V::load(p);
        if v.any_ge(floor) {
            let e = exp(v.sub(vm));
            e.store(p);
            s = s.add(e);
        } else {
            V::splat(0.0).store(p);
        }
    }
    let z = V::splat(0.0);
    let mut sum = hsum(s, z, z, z);
    for v in &mut x[whole..] {
        *v = super::fast_exp(*v - mx);
        sum += *v;
    }
    let inv = if sum > 0.0 && sum.is_finite() { 1.0 / sum } else { 0.0 };
    let vi = V::splat(inv);
    for i in (0..whole).step_by(V::N) {
        let p = x.as_mut_ptr().add(i);
        V::load(p).mul(vi).store(p);
    }
    for v in &mut x[whole..] {
        *v *= inv;
    }
}

#[inline(always)]
unsafe fn quant8_ptr<V: Simd>(x: *const f32, inv: f32, out: *mut i8, n: usize) {
    let whole = n - n % (4 * V::N);
    let vi = V::splat(inv);
    let (lo, hi) = (V::splat(-127.0), V::splat(127.0));
    for i in (0..whole).step_by(4 * V::N) {
        let mut v = [vi; 4];
        for (l, v) in v.iter_mut().enumerate() {
            *v = V::load(x.add(i + l * V::N)).mul(vi).max(lo).min(hi);
        }
        V::store_i8(v, out.add(i));
    }
    for i in whole..n {
        *out.add(i) = (*x.add(i) * inv).round_ties_even().clamp(-127.0, 127.0) as i8;
    }
}

#[inline(always)]
unsafe fn quant8_v<V: Simd>(x: &[f32], inv: f32, out: &mut [i8]) {
    quant8_ptr::<V>(x.as_ptr(), inv, out.as_mut_ptr(), x.len().min(out.len()));
}

#[inline(always)]
unsafe fn quantize_group<V: Simd>(x: *const f32, g: usize, amax: f32, q: *mut i8, sa: &mut f32) {
    if amax == 0.0 {
        *sa = 0.0;
        q.write_bytes(0, g);
    } else {
        *sa = amax / 127.0;
        quant8_ptr::<V>(x, 127.0 / amax, q, g);
    }
}

#[inline(always)]
unsafe fn quantize_row_v<V: Simd>(x: &[f32], g: usize, q: &mut [i8], sa: &mut [f32]) {
    let ng = x.len() / g;
    assert!(g % 16 == 0 && q.len() >= ng * g && sa.len() >= ng);
    for (c, sa) in sa[..ng].iter_mut().enumerate() {
        let p = x.as_ptr().add(c * g);
        let mut m = [V::splat(0.0); 2];
        for i in (0..g).step_by(2 * V::N) {
            m[0] = m[0].max(V::load(p.add(i)).abs());
            m[1] = m[1].max(V::load(p.add(i + V::N)).abs());
        }
        quantize_group::<V>(p, g, hmax(m[0].max(m[1])), q.as_mut_ptr().add(c * g), sa);
    }
}

#[inline(always)]
unsafe fn norm_quantize_row_v<V: Simd>(x: &[f32], inv: f32, weight: &[f32], g: usize, q: &mut [i8], sa: &mut [f32]) {
    let ng = x.len() / g;
    assert!(g % 16 == 0 && g <= 64 && weight.len() >= ng * g && q.len() >= ng * g && sa.len() >= ng);
    let vi = V::splat(inv);
    let mut tmp = [0.0f32; 64];
    for (c, sa) in sa[..ng].iter_mut().enumerate() {
        let (p, w) = (x.as_ptr().add(c * g), weight.as_ptr().add(c * g));
        let mut m = [V::splat(0.0); 2];
        for i in (0..g).step_by(2 * V::N) {
            for (l, m) in m.iter_mut().enumerate() {
                let o = i + l * V::N;
                let y = V::load(p.add(o)).mul(vi).mul(V::load(w.add(o)));
                y.store(tmp.as_mut_ptr().add(o));
                *m = m.max(y.abs());
            }
        }
        quantize_group::<V>(tmp.as_ptr(), g, hmax(m[0].max(m[1])), q.as_mut_ptr().add(c * g), sa);
    }
}

// ============================================================================
// Attention and dense products
// ============================================================================

/// Dot products of `Q` queries and `R` keys, with `Q * R` sums in registers.
#[inline(always)]
unsafe fn scores_v<V: Simd, const Q: usize, const R: usize>(q: &[&[f32]; Q], k: *const u16, hd: usize, scale: __m128, u: usize, s: &[*mut f32; Q]) {
    let mut acc = [[V::splat(0.0); R]; Q];
    for i in (0..hd).step_by(V::N) {
        let mut key = [V::splat(0.0); R];
        for (r, key) in key.iter_mut().enumerate() {
            *key = V::load16(k.add((u + r) * hd + i));
        }
        for (acc, q) in acc.iter_mut().zip(q) {
            for (acc, key) in acc.iter_mut().zip(key) {
                *acc = key.mul_add(V::load(q.as_ptr().add(i)), *acc);
            }
        }
    }
    let mut sums = [0.0f32; 8];
    for first in (0..Q * R).step_by(4) {
        let mut v = [V::splat(0.0); 4];
        for (l, v) in v.iter_mut().enumerate() {
            if first + l < Q * R {
                *v = acc[(first + l) / R][(first + l) % R];
            }
        }
        _mm_storeu_ps(sums.as_mut_ptr().add(first), _mm_mul_ps(V::hsum4(v), scale));
    }
    for (i, &s) in s.iter().enumerate() {
        for r in 0..R {
            *s.add(u + r) = sums[i * R + r];
        }
    }
}

/// `out[q] = sum_u s[q][u] * v[u]`, `W` vectors at a time with `Q * W` sums in registers.
#[inline(always)]
unsafe fn values_v<V: Simd, const Q: usize, const W: usize>(s: &[*mut f32; Q], v: *const u16, len: usize, hd: usize, out: &mut [&mut [f32]; Q]) {
    // Blocks of rows that stay in the first cache for every pass.
    const ROWS: usize = 96;
    for u0 in (0..len).step_by(ROWS) {
        let u1 = (u0 + ROWS).min(len);
        for i in (0..hd).step_by(W * V::N) {
            let mut acc = [[V::splat(0.0); W]; Q];
            if u0 > 0 {
                for (acc, out) in acc.iter_mut().zip(out.iter()) {
                    for (w, acc) in acc.iter_mut().enumerate() {
                        *acc = V::load(out.as_ptr().add(i + w * V::N));
                    }
                }
            }
            for u in u0..u1 {
                let mut val = [V::splat(0.0); W];
                for (w, val) in val.iter_mut().enumerate() {
                    *val = V::load16(v.add(u * hd + i + w * V::N));
                }
                for (acc, &s) in acc.iter_mut().zip(s) {
                    let weight = V::splat(*s.add(u));
                    for (acc, val) in acc.iter_mut().zip(val) {
                        *acc = val.mul_add(weight, *acc);
                    }
                }
            }
            for (acc, out) in acc.iter().zip(out.iter_mut()) {
                for (w, acc) in acc.iter().enumerate() {
                    acc.store(out.as_mut_ptr().add(i + w * V::N));
                }
            }
        }
    }
}

/// Head sizes that the attention kernels accept.
#[inline(always)]
pub(super) fn attention_fits(hd: usize) -> bool {
    hd % 64 == 0
}

#[inline(always)]
unsafe fn attention_v<V: Simd, const Q: usize>(q: [&[f32]; Q], k: &[u16], v: &[u16], len: usize, hd: usize, scale: f32, mut out: [&mut [f32]; Q]) {
    const STACK: usize = 1024;
    assert!(attention_fits(hd) && k.len() >= len * hd && v.len() >= len * hd);
    assert!(q.iter().all(|q| q.len() >= hd) && out.iter().all(|o| o.len() >= hd));
    if len == 0 {
        for out in out {
            out.fill(0.0);
        }
        return;
    }
    let mut stack = [MaybeUninit::<f32>::uninit(); STACK];
    let mut heap = alloc::vec::Vec::new();
    let base: *mut f32 = if Q * len <= STACK {
        stack.as_mut_ptr().cast()
    } else {
        heap.resize(Q * len, 0.0f32);
        heap.as_mut_ptr()
    };
    let mut s = [base; Q];
    for (i, s) in s.iter_mut().enumerate() {
        *s = base.add(i * len);
    }
    let vs = _mm_set1_ps(scale);
    let mut u = 0;
    // Eight sums hide the latency of the multiplications.
    if Q == 4 {
        while u + 2 <= len {
            scores_v::<V, Q, 2>(&q, k.as_ptr(), hd, vs, u, &s);
            u += 2;
        }
    } else {
        while u + 4 <= len {
            scores_v::<V, Q, 4>(&q, k.as_ptr(), hd, vs, u, &s);
            u += 4;
        }
    }
    while u < len {
        scores_v::<V, Q, 1>(&q, k.as_ptr(), hd, vs, u, &s);
        u += 1;
    }
    for &s in &s {
        softmax_v::<V>(core::slice::from_raw_parts_mut(s, len));
    }
    match Q {
        1 => values_v::<V, Q, 8>(&s, v.as_ptr(), len, hd, &mut out),
        2 => values_v::<V, Q, 4>(&s, v.as_ptr(), len, hd, &mut out),
        _ => values_v::<V, Q, 2>(&s, v.as_ptr(), len, hd, &mut out),
    }
}

#[inline(always)]
unsafe fn dense_v<V: Simd>(w: &[u16], n: usize, k: usize, a: &[f32], m: usize, j0: usize, j1: usize, out: &mut [f32]) {
    assert!(k % 8 == 0 && j0 <= j1 && j1 <= n && w.len() >= n * k && a.len() >= m * k && out.len() >= m * n);
    // Converts each weight once for up to `R` rows.
    #[inline(always)]
    unsafe fn tile<V: Simd, const R: usize, const J: usize>(w: *const u16, k: usize, a: *const f32, out: *mut f32, n: usize) {
        let mut acc = [[V::splat(0.0); J]; R];
        for i in (0..k).step_by(V::N) {
            let mut weight = [V::splat(0.0); J];
            for (j, weight) in weight.iter_mut().enumerate() {
                *weight = V::load16(w.add(j * k + i));
            }
            for (r, acc) in acc.iter_mut().enumerate() {
                let act = V::load(a.add(r * k + i));
                for (acc, weight) in acc.iter_mut().zip(weight) {
                    *acc = weight.mul_add(act, *acc);
                }
            }
        }
        for (r, acc) in acc.iter().enumerate() {
            for (j, acc) in acc.iter().enumerate() {
                let z = V::splat(0.0);
                *out.add(r * n + j) = _mm_cvtss_f32(V::hsum4([*acc, z, z, z]));
            }
        }
    }
    let mut r = 0;
    while r < m {
        let rows = if m - r >= 4 { 4 } else { 1 };
        let ap = a.as_ptr().add(r * k);
        let op = out.as_mut_ptr().add(r * n);
        let mut j = j0;
        while j < j1 {
            let (wp, op) = (w.as_ptr().add(j * k), op.add(j));
            let cols = match (rows, j1 - j) {
                (4, 2..) => {
                    tile::<V, 4, 2>(wp, k, ap, op, n);
                    2
                }
                (4, _) => {
                    tile::<V, 4, 1>(wp, k, ap, op, n);
                    1
                }
                (_, 8..) => {
                    tile::<V, 1, 8>(wp, k, ap, op, n);
                    8
                }
                _ => {
                    tile::<V, 1, 1>(wp, k, ap, op, n);
                    1
                }
            };
            j += cols;
        }
        r += rows;
    }
}

pub(super) const BLOCK: usize = 16;

#[inline(always)]
unsafe fn max_blocks_v<V: Simd>(x: &[f32], blocks: &mut [f32]) -> f32 {
    let mut mx = f32::NEG_INFINITY;
    for (x, block) in x.chunks_exact(BLOCK).zip(blocks) {
        let mut m = V::load(x.as_ptr());
        for i in (V::N..BLOCK).step_by(V::N) {
            m = m.max(V::load(x.as_ptr().add(i)));
        }
        *block = hmax(m);
        mx = if *block > mx { *block } else { mx };
    }
    mx
}

#[inline(always)]
unsafe fn sum_exp_v<V: Simd>(x: &[f32], max: f32, blocks: &[f32]) -> f64 {
    let vm = V::splat(max);
    let mut s = V::splat(0.0);
    for (x, &block) in x.chunks_exact(BLOCK).zip(blocks) {
        // exp(-18) is below the precision of the sum.
        if block >= max - 18.0 {
            for i in (0..BLOCK).step_by(V::N) {
                s = s.add(exp(V::load(x.as_ptr().add(i)).sub(vm)));
            }
        }
    }
    let z = V::splat(0.0);
    hsum(s, z, z, z) as f64
}

// ============================================================================
// Quantized products
// ============================================================================

/// Packed weights with eight outputs per panel. Each 32-byte block holds four bytes per output,
/// and each byte holds the weights of activations `l`, `l + 4` (and `l + 8`, `l + 12` with 2 bits).
pub(super) struct Weights<'a> {
    pub w: &'a [u8],
    pub scales: &'a [u16],
    /// Outputs, which may end inside the last panel.
    pub n: usize,
    pub k: usize,
    pub group: usize,
    pub mul: f32,
    /// The two magnitudes `(M, B)` of 2-bit weights, which stand for `-M, -B, B, M`.
    pub levels: Option<(i8, i8)>,
}

/// Rows that share one pass over the weights, so their activations stay in the first cache.
const ROWS: usize = 16;

struct Job {
    w: *const u8,
    /// Bytes from one panel to the next.
    panel: usize,
    scales: *const u16,
    q: *const i8,
    /// `ROWS x groups`, the sums of the activations times the weight offset.
    offset: *const i32,
    ax: *const f32,
    out: *mut f32,
    stride: usize,
    k: usize,
    group: usize,
    levels: (i32, i32),
}

impl Job {
    #[inline(always)]
    unsafe fn at(&self, panel: usize, row: usize) -> Self {
        let ng = self.k / self.group;
        Self {
            w: self.w.add(panel * self.panel),
            scales: self.scales.add(panel * ng * 8),
            q: self.q.add(row * self.k),
            offset: self.offset.add(row * ng),
            ax: self.ax.add(row * ng),
            out: self.out.add(row * self.stride + panel * 8),
            ..*self
        }
    }
}

impl Weights<'_> {
    /// `out[r * stride + j - c0] = q[r] * w[j]^T` for the outputs `j` of the panels `jp0..jp1`.
    #[allow(clippy::too_many_arguments)]
    pub(super) fn multiply(&self, q: &[i8], sa: &[f32], rows: usize, jp0: usize, jp1: usize, out: &mut [f32], c0: usize, stride: usize) {
        let (k, group) = (self.k, self.group);
        if rows == 0 || jp0 >= jp1 {
            return;
        }
        let ng = k / group;
        let panel = if self.levels.is_some() { k * 2 } else { k * 4 };
        let last = (jp1 * 8).min(self.n);
        assert!(group > 0 && group <= 64 && group % 16 == 0 && k % group == 0);
        assert!(q.len() >= rows * k && sa.len() >= rows * ng);
        assert!(self.w.len() >= jp1 * panel && self.scales.len() >= jp1 * ng * 8);
        assert!(c0 <= jp0 * 8 && last > (jp1 - 1) * 8 && last - c0 <= stride);
        assert!(out.len() >= (rows - 1) * stride + last - c0);

        const STACK: usize = ROWS * 32;
        let mut stack = [MaybeUninit::<(i32, f32)>::uninit(); STACK];
        let mut heap = alloc::vec::Vec::new();
        let base: *mut (i32, f32) = if ROWS * ng <= STACK {
            stack.as_mut_ptr().cast()
        } else {
            heap.reserve_exact(ROWS * ng);
            heap.as_mut_ptr()
        };
        // Two arrays of `ROWS x groups` in the same space.
        let (offset, ax) = (base.cast::<i32>(), unsafe { base.cast::<f32>().add(ROWS * ng) });
        let (m, b) = self.levels.map_or((0, 0), |(m, b)| (m as i32, b as i32));
        let bias = if self.levels.is_some() { -m } else { -128 };
        let whole = last / 8;
        let mut r0 = 0;
        while r0 < rows {
            let nr = (rows - r0).min(ROWS);
            // SAFETY: the asserts above cover all pointers, and `level` checked the CPU.
            unsafe {
                let qp = q.as_ptr().add(r0 * k);
                offsets(qp, nr * ng, group, bias, offset);
                for i in 0..nr * ng {
                    *ax.add(i) = sa[r0 * ng + i] * self.mul;
                }
                let mut job = Job {
                    w: self.w.as_ptr().add(jp0 * panel),
                    panel,
                    scales: self.scales.as_ptr().add(jp0 * ng * 8),
                    q: qp,
                    offset,
                    ax,
                    out: out.as_mut_ptr().add(r0 * stride + jp0 * 8 - c0),
                    stride,
                    k,
                    group,
                    levels: (m, b),
                };
                let panels = whole.saturating_sub(jp0);
                self.run(&job, panels, nr);
                if last % 8 != 0 {
                    // The last panel has fewer outputs.
                    let mut part = [0.0f32; ROWS * 8];
                    let (to, cols) = (job.out.add(panels * 8), last % 8);
                    job = Job { out: part.as_mut_ptr(), stride: 8, ..job.at(panels, 0) };
                    self.run(&job, 1, nr);
                    for r in 0..nr {
                        to.add(r * stride).copy_from_nonoverlapping(part.as_ptr().add(r * 8), cols);
                    }
                }
            }
            r0 += nr;
        }
    }

    unsafe fn run(&self, job: &Job, panels: usize, rows: usize) {
        #[target_feature(enable = "ssse3,sse4.1")]
        unsafe fn sse(two: bool, job: &Job, panels: usize, rows: usize) {
            if two {
                tiles::<Pairs<__m128, true>>(job, panels, rows)
            } else {
                tiles::<Pairs<__m128, false>>(job, panels, rows)
            }
        }
        #[target_feature(enable = "avx2,fma,f16c")]
        unsafe fn avx2(two: bool, job: &Job, panels: usize, rows: usize) {
            if two {
                tiles::<Pairs<__m256, true>>(job, panels, rows)
            } else {
                tiles::<Pairs<__m256, false>>(job, panels, rows)
            }
        }
        #[target_feature(enable = "avx2,fma,f16c,avxvnni")]
        unsafe fn vnni(two: bool, job: &Job, panels: usize, rows: usize) {
            if two {
                tiles::<Quads<false, true>>(job, panels, rows)
            } else {
                tiles::<Quads<false, false>>(job, panels, rows)
            }
        }
        #[target_feature(enable = "avx2,fma,f16c,avx512f,avx512bw,avx512vl,avx512vnni")]
        unsafe fn avx512(two: bool, job: &Job, panels: usize, rows: usize) {
            let wide = panels / 2;
            if two {
                tiles::<Wide<true>>(job, wide, rows);
                tiles::<Quads<true, true>>(&job.at(wide * 2, 0), panels % 2, rows)
            } else {
                tiles::<Wide<false>>(job, wide, rows);
                tiles::<Quads<true, false>>(&job.at(wide * 2, 0), panels % 2, rows)
            }
        }
        let two = self.levels.is_some();
        match level() {
            Level::Avx512 => avx512(two, job, panels, rows),
            Level::Vnni => vnni(two, job, panels, rows),
            Level::Avx2 => avx2(two, job, panels, rows),
            _ => sse(two, job, panels, rows),
        }
    }
}

/// `bias * sum(q)` for each group.
unsafe fn offsets(q: *const i8, groups: usize, group: usize, bias: i32, out: *mut i32) {
    #[inline(always)]
    unsafe fn run<V: Simd>(q: *const i8, groups: usize, group: usize, bias: i32, out: *mut i32) {
        for c in 0..groups {
            let mut s = V::isplat16(0);
            for i in (0..group).step_by(V::N * 4) {
                // Up to four sums of at most 256 fit 16 bits.
                s = V::iadd16(s, V::imaddubs(V::isplat8(1), V::iload(q.add(c * group + i).cast())));
            }
            let mut lanes = [0.0f32; 8];
            V::to_f32(V::imadd(s, V::isplat16(1))).store(lanes.as_mut_ptr());
            *out.add(c) = lanes[..V::N].iter().sum::<f32>() as i32 * bias;
        }
    }
    #[target_feature(enable = "avx2,fma,f16c")]
    unsafe fn avx2(q: *const i8, groups: usize, group: usize, bias: i32, out: *mut i32) {
        run::<__m256>(q, groups, group, bias, out)
    }
    #[target_feature(enable = "ssse3,sse4.1")]
    unsafe fn sse(q: *const i8, groups: usize, group: usize, bias: i32, out: *mut i32) {
        run::<__m128>(q, groups, group, bias, out)
    }
    // Groups of 16 and 48 are no multiple of 32.
    if level() >= Level::Avx2 && group % 32 == 0 {
        avx2(q, groups, group, bias, out)
    } else {
        sse(q, groups, group, bias, out)
    }
}

/// A product of `R` rows and `P` units of `WIDTH` panels.
trait Tile {
    const WIDTH: usize;
    unsafe fn tile<const R: usize, const P: usize>(job: &Job);
}

/// Splits `units` and `rows` into tiles. Eight sums per step hide the latency of the products.
#[inline(always)]
unsafe fn tiles<T: Tile>(job: &Job, units: usize, rows: usize) {
    let whole = rows / 4 * 4;
    if whole > 0 || rows == 3 {
        for p in 0..units {
            for r in (0..whole).step_by(4) {
                T::tile::<4, 1>(&job.at(p * T::WIDTH, r));
            }
            if rows % 4 == 3 {
                T::tile::<3, 1>(&job.at(p * T::WIDTH, whole));
            }
        }
    }
    let mut p = 0;
    match rows % 4 {
        1 => {
            while p + 4 <= units {
                T::tile::<1, 4>(&job.at(p * T::WIDTH, whole));
                p += 4;
            }
            while p < units {
                T::tile::<1, 1>(&job.at(p * T::WIDTH, whole));
                p += 1;
            }
        }
        2 => {
            while p + 2 <= units {
                T::tile::<2, 2>(&job.at(p * T::WIDTH, whole));
                p += 2;
            }
            if p < units {
                T::tile::<2, 1>(&job.at(p * T::WIDTH, whole));
            }
        }
        _ => {}
    }
}

/// Fetches the place that the next tile reads at this step, once per cache line. The weights of a
/// model do not fit the second cache, and the CPU does not see this pattern across pages.
#[inline(always)]
unsafe fn ahead(w: *const u8, tile: usize, step: usize) {
    if step % 2 == 0 {
        // Prefetching never faults, so it may pass the end of the weights.
        _mm_prefetch::<_MM_HINT_T0>(w.wrapping_add(tile).cast());
    }
}

/// `pmaddubsw` kernels. Sums stay in 16 bits as long as they fit.
struct Pairs<V, const TWO: bool>(core::marker::PhantomData<V>);

impl<V: Simd, const TWO: bool> Tile for Pairs<V, TWO> {
    const WIDTH: usize = 1;

    #[inline(always)]
    unsafe fn tile<const R: usize, const P: usize>(job: &Job) {
        let (k, g, ng) = (job.k, job.group, job.k / job.group);
        // A panel is one 256-bit vector or two 128-bit vectors.
        for half in (0..8).step_by(V::N) {
            let mut acc = [[V::splat(0.0); P]; R];
            for c in 0..ng {
                let mut sums = [[V::isplat32(0); P]; R];
                if TWO {
                    let mut codes = [[V::isplat32(0); P]; R];
                    let mut highs = codes;
                    let (three, one) = (V::isplat8(3), V::isplat8(1));
                    for i in (0..g).step_by(16) {
                        let q = job.q.add(c * g + i);
                        for p in 0..P {
                            let w = job.w.add(p * job.panel + (c * g + i) * 2 + half * 4);
                            ahead(w, P * job.panel, i / 16);
                            let x = V::iload(w);
                            macro_rules! quad {
                                ($s:literal) => {
                                    let code = V::iand(V::ishr16::<{ 2 * $s }>(x), three);
                                    let high = V::iand(V::ishr16::<{ 2 * $s + 1 }>(x), one);
                                    for r in 0..R {
                                        let a = V::iquad(q.add(r * k + 4 * $s));
                                        codes[r][p] = V::iadd16(codes[r][p], V::imaddubs(code, a));
                                        highs[r][p] = V::iadd16(highs[r][p], V::imaddubs(high, a));
                                    }
                                };
                            }
                            quad!(0);
                            quad!(1);
                            quad!(2);
                            quad!(3);
                        }
                    }
                    let (m, b) = job.levels;
                    let (low, high) = (V::isplat16((m - b) as i16), V::isplat16((3 * b - m) as i16));
                    for r in 0..R {
                        for p in 0..P {
                            sums[r][p] = V::iadd32(V::imadd(codes[r][p], low), V::imadd(highs[r][p], high));
                        }
                    }
                } else {
                    let (flip, nibble, ones) = (V::isplat8(-120), V::isplat8(15), V::isplat16(1));
                    // Four blocks add eight pairs of at most 2 * 15 * 127.
                    for i0 in (0..g).step_by(32) {
                        let mut pairs = [[V::isplat32(0); P]; R];
                        for i in (i0..(i0 + 32).min(g)).step_by(8) {
                            let q = job.q.add(c * g + i);
                            for p in 0..P {
                                let w = job.w.add(p * job.panel + (c * g + i) * 4 + half * 4);
                                ahead(w, P * job.panel, i / 8);
                                let x = V::ixor(V::iload(w), flip);
                                let lo = V::iand(x, nibble);
                                let hi = V::iand(V::ishr16::<4>(x), nibble);
                                for r in 0..R {
                                    let a = V::imaddubs(lo, V::iquad(q.add(r * k)));
                                    let b = V::imaddubs(hi, V::iquad(q.add(r * k + 4)));
                                    pairs[r][p] = V::iadd16(V::iadd16(pairs[r][p], a), b);
                                }
                            }
                        }
                        for r in 0..R {
                            for p in 0..P {
                                sums[r][p] = V::iadd32(sums[r][p], V::imadd(pairs[r][p], ones));
                            }
                        }
                    }
                    for sums in sums.iter_mut().flatten() {
                        *sums = V::ishl32::<4>(*sums);
                    }
                }
                for p in 0..P {
                    let scale = V::load16(job.scales.add((p * ng + c) * 8 + half));
                    for r in 0..R {
                        let sum = V::iadd32(sums[r][p], V::isplat32(*job.offset.add(r * ng + c)));
                        let scale = scale.mul(V::splat(*job.ax.add(r * ng + c)));
                        acc[r][p] = V::to_f32(sum).mul_add(scale, acc[r][p]);
                    }
                }
            }
            for (r, acc) in acc.iter().enumerate() {
                for (p, acc) in acc.iter().enumerate() {
                    acc.store(job.out.add(r * job.stride + p * 8 + half));
                }
            }
        }
    }
}

/// The table `code -> w + M` for the low or the high two bits of a nibble.
#[inline(always)]
fn table((m, b): (i32, i32), high: bool) -> [u8; 16] {
    let mut t = [0u8; 16];
    for (i, t) in t.iter_mut().enumerate() {
        let code = if high { i >> 2 } else { i & 3 };
        *t = ([-m, -b, b, m][code] + m) as u8;
    }
    t
}

/// 256-bit `vpdpbusd` kernels, with the AVX-VNNI or the AVX-512 encoding.
struct Quads<const EVEX: bool, const TWO: bool>;

impl<const EVEX: bool, const TWO: bool> Tile for Quads<EVEX, TWO> {
    const WIDTH: usize = 1;

    #[inline(always)]
    unsafe fn tile<const R: usize, const P: usize>(job: &Job) {
        #[inline(always)]
        unsafe fn dp<const EVEX: bool>(s: __m256i, w: __m256i, a: *const i8) -> __m256i {
            let a = _mm256_set1_epi32(a.cast::<i32>().read_unaligned());
            if EVEX {
                _mm256_dpbusd_epi32(s, w, a)
            } else {
                _mm256_dpbusd_avx_epi32(s, w, a)
            }
        }
        let (k, g, ng) = (job.k, job.group, job.k / job.group);
        let step = if TWO { 16 } else { 8 };
        let nibble = _mm256_set1_epi8(15);
        let lut = [table(job.levels, false), table(job.levels, true)];
        let t0 = _mm256_broadcastsi128_si256(_mm_loadu_si128(lut[0].as_ptr().cast()));
        let t1 = _mm256_broadcastsi128_si256(_mm_loadu_si128(lut[1].as_ptr().cast()));
        let mut acc = [[_mm256_setzero_ps(); P]; R];
        for c in 0..ng {
            let mut lo = [[_mm256_setzero_si256(); P]; R];
            let mut hi = lo;
            for (r, hi) in hi.iter_mut().enumerate() {
                *hi = [_mm256_set1_epi32(*job.offset.add(r * ng + c)); P];
            }
            for i in (0..g).step_by(step) {
                let q = job.q.add(c * g + i);
                for p in 0..P {
                    let w = job.w.add(p * job.panel + (c * g + i) / step * 32);
                    ahead(w, P * job.panel, i / step);
                    let x = _mm256_loadu_si256(w.cast());
                    if TWO {
                        let (l, h) = (_mm256_and_si256(x, nibble), _mm256_and_si256(_mm256_srli_epi16::<4>(x), nibble));
                        let w = [
                            _mm256_shuffle_epi8(t0, l),
                            _mm256_shuffle_epi8(t1, l),
                            _mm256_shuffle_epi8(t0, h),
                            _mm256_shuffle_epi8(t1, h),
                        ];
                        for r in 0..R {
                            let q = q.add(r * k);
                            lo[r][p] = dp::<EVEX>(lo[r][p], w[0], q);
                            hi[r][p] = dp::<EVEX>(hi[r][p], w[1], q.add(4));
                            lo[r][p] = dp::<EVEX>(lo[r][p], w[2], q.add(8));
                            hi[r][p] = dp::<EVEX>(hi[r][p], w[3], q.add(12));
                        }
                    } else {
                        let x = _mm256_xor_si256(x, _mm256_set1_epi8(-120));
                        // The high nibbles stay in place, 16 times too large like the final sum.
                        let (l, h) = (_mm256_and_si256(x, nibble), _mm256_andnot_si256(nibble, x));
                        for r in 0..R {
                            let q = q.add(r * k);
                            lo[r][p] = dp::<EVEX>(lo[r][p], l, q);
                            hi[r][p] = dp::<EVEX>(hi[r][p], h, q.add(4));
                        }
                    }
                }
            }
            for p in 0..P {
                let scale = __m256::load16(job.scales.add((p * ng + c) * 8));
                for r in 0..R {
                    let low = if TWO { lo[r][p] } else { _mm256_slli_epi32::<4>(lo[r][p]) };
                    let sum = _mm256_cvtepi32_ps(_mm256_add_epi32(low, hi[r][p]));
                    let scale = _mm256_mul_ps(scale, _mm256_set1_ps(*job.ax.add(r * ng + c)));
                    acc[r][p] = _mm256_fmadd_ps(sum, scale, acc[r][p]);
                }
            }
        }
        for (r, acc) in acc.iter().enumerate() {
            for (p, acc) in acc.iter().enumerate() {
                acc.store(job.out.add(r * job.stride + p * 8));
            }
        }
    }
}

/// 512-bit `vpdpbusd` kernels. Each vector holds two panels.
struct Wide<const TWO: bool>;

impl<const TWO: bool> Tile for Wide<TWO> {
    const WIDTH: usize = 2;

    #[inline(always)]
    unsafe fn tile<const R: usize, const P: usize>(job: &Job) {
        #[inline(always)]
        unsafe fn dp(s: __m512i, w: __m512i, a: *const i8) -> __m512i {
            _mm512_dpbusd_epi32(s, w, _mm512_set1_epi32(a.cast::<i32>().read_unaligned()))
        }
        let (k, g, ng) = (job.k, job.group, job.k / job.group);
        let step = if TWO { 16 } else { 8 };
        let nibble = _mm512_set1_epi8(15);
        let lut = [table(job.levels, false), table(job.levels, true)];
        let t0 = _mm512_broadcast_i32x4(_mm_loadu_si128(lut[0].as_ptr().cast()));
        let t1 = _mm512_broadcast_i32x4(_mm_loadu_si128(lut[1].as_ptr().cast()));
        let mut acc = [[_mm512_setzero_ps(); P]; R];
        for c in 0..ng {
            let mut lo = [[_mm512_setzero_si512(); P]; R];
            let mut hi = lo;
            for (r, hi) in hi.iter_mut().enumerate() {
                *hi = [_mm512_set1_epi32(*job.offset.add(r * ng + c)); P];
            }
            for i in (0..g).step_by(step) {
                let q = job.q.add(c * g + i);
                for p in 0..P {
                    let w = job.w.add(2 * p * job.panel + (c * g + i) / step * 32);
                    ahead(w, 2 * P * job.panel, i / step);
                    ahead(w.add(job.panel), 2 * P * job.panel, i / step);
                    let x = _mm512_inserti64x4::<1>(
                        _mm512_castsi256_si512(_mm256_loadu_si256(w.cast())),
                        _mm256_loadu_si256(w.add(job.panel).cast()),
                    );
                    if TWO {
                        let (l, h) = (_mm512_and_si512(x, nibble), _mm512_and_si512(_mm512_srli_epi16::<4>(x), nibble));
                        let w = [
                            _mm512_shuffle_epi8(t0, l),
                            _mm512_shuffle_epi8(t1, l),
                            _mm512_shuffle_epi8(t0, h),
                            _mm512_shuffle_epi8(t1, h),
                        ];
                        for r in 0..R {
                            let q = q.add(r * k);
                            lo[r][p] = dp(lo[r][p], w[0], q);
                            hi[r][p] = dp(hi[r][p], w[1], q.add(4));
                            lo[r][p] = dp(lo[r][p], w[2], q.add(8));
                            hi[r][p] = dp(hi[r][p], w[3], q.add(12));
                        }
                    } else {
                        let x = _mm512_xor_si512(x, _mm512_set1_epi8(-120));
                        let (l, h) = (_mm512_and_si512(x, nibble), _mm512_andnot_si512(nibble, x));
                        for r in 0..R {
                            let q = q.add(r * k);
                            lo[r][p] = dp(lo[r][p], l, q);
                            hi[r][p] = dp(hi[r][p], h, q.add(4));
                        }
                    }
                }
            }
            for p in 0..P {
                let s = job.scales.add((2 * p * ng + c) * 8);
                let scale = _mm512_cvtph_ps(_mm256_inserti128_si256::<1>(
                    _mm256_castsi128_si256(_mm_loadu_si128(s.cast())),
                    _mm_loadu_si128(s.add(ng * 8).cast()),
                ));
                for r in 0..R {
                    let low = if TWO { lo[r][p] } else { _mm512_slli_epi32::<4>(lo[r][p]) };
                    let sum = _mm512_cvtepi32_ps(_mm512_add_epi32(low, hi[r][p]));
                    let scale = _mm512_mul_ps(scale, _mm512_set1_ps(*job.ax.add(r * ng + c)));
                    acc[r][p] = _mm512_fmadd_ps(sum, scale, acc[r][p]);
                }
            }
        }
        for (r, acc) in acc.iter().enumerate() {
            for (p, acc) in acc.iter().enumerate() {
                _mm512_storeu_ps(job.out.add(r * job.stride + p * 16), *acc);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::{f16_to_f32, f32_to_f16, fast_exp};
    use super::*;
    use alloc::vec::Vec;

    struct Rng(u64);

    impl Rng {
        fn next(&mut self) -> u64 {
            self.0 ^= self.0 << 13;
            self.0 ^= self.0 >> 7;
            self.0 ^= self.0 << 17;
            self.0
        }
        fn unit(&mut self) -> f32 {
            (self.next() % 20001) as f32 / 10000.0 - 1.0
        }
        fn floats(&mut self, n: usize, scale: f32) -> Vec<f32> {
            (0..n).map(|_| self.unit() * scale).collect()
        }
        fn halves(&mut self, n: usize) -> Vec<u16> {
            (0..n).map(|_| f32_to_f16(self.unit())).collect()
        }
    }

    fn close(a: &[f32], b: &[f32], tol: f32) {
        assert_eq!(a.len(), b.len());
        for (i, (x, y)) in a.iter().zip(b).enumerate() {
            assert!((x - y).abs() <= tol * (1.0 + y.abs()), "{i}: {x} and {y}");
        }
    }

    /// Runs a kernel with every vector type that the CPU has.
    macro_rules! each {
        ($kernel:ident $(::<$c:literal>)? ($($arg:expr),* $(,)?), $check:expr) => {
            if supported(Level::Sse) {
                #[allow(unused_unsafe)]
                let r = unsafe { $kernel::<__m128 $(, $c)?>($($arg),*) };
                $check(r);
            }
            if supported(Level::Avx2) {
                #[allow(unused_unsafe)]
                let r = unsafe { $kernel::<__m256 $(, $c)?>($($arg),*) };
                $check(r);
            }
        };
    }

    fn expected(w: &Weights, q: &[i8], sa: &[f32], rows: usize) -> Vec<f32> {
        let ng = w.k / w.group;
        let mut out = vec![0.0; rows * w.n];
        for r in 0..rows {
            for j in 0..w.n {
                let (panel, o) = (j / 8, j % 8);
                let mut sum = 0.0f64;
                for c in 0..ng {
                    let mut dot = 0i32;
                    for i in c * w.group..(c + 1) * w.group {
                        let a = q[r * w.k + i] as i32;
                        dot += a * match w.levels {
                            Some((m, b)) => {
                                let byte = w.w[panel * w.k * 2 + i / 16 * 32 + o * 4 + i % 4];
                                let code = byte >> (i / 4 % 4 * 2) & 3;
                                [-(m as i32), -(b as i32), b as i32, m as i32][code as usize]
                            }
                            None => {
                                let byte = w.w[panel * w.k * 4 + i / 8 * 32 + o * 4 + i % 4];
                                (if i / 4 % 2 == 1 { byte & 0xf0 } else { byte << 4 }) as i8 as i32
                            }
                        };
                    }
                    let scale = f16_to_f32(w.scales[(panel * ng + c) * 8 + o]);
                    sum += dot as f64 * (scale * w.mul * sa[r * ng + c]) as f64;
                }
                out[r * w.n + j] = sum as f32;
            }
        }
        out
    }

    #[test]
    fn products_match_the_definition() {
        let mut rng = Rng(7);
        for group in [16, 32, 48, 64] {
            for n in [5usize, 8, 24, 45, 80] {
                for rows in [1, 2, 3, 4, 5, 6, 7, 17] {
                    for levels in [None, Some((127i8, 38i8)), Some((64, 1)), Some((91, 90))] {
                        let k = group * 3;
                        let panels = n.div_ceil(8);
                        let bytes = panels * k * if levels.is_some() { 2 } else { 4 };
                        // Extreme values first, to catch overflows.
                        let extreme = rows == 4;
                        let w: Vec<u8> = (0..bytes).map(|_| if extreme { 0x77 } else { rng.next() as u8 }).collect();
                        let w = if extreme && levels.is_some() { vec![0xff; bytes] } else { w };
                        let q: Vec<i8> = (0..rows * k)
                            .map(|_| if extreme { 127 } else { (rng.next() % 255) as i8 })
                            .map(|v| v.max(-127))
                            .collect();
                        let scales = rng.halves(panels * 3 * 8);
                        let sa = rng.floats(rows * 3, 0.1);
                        let w = Weights { w: &w, scales: &scales, n, k, group, mul: 1.0 / 16.0, levels };
                        let want = expected(&w, &q, &sa, rows);
                        if on() {
                            let mut out = vec![0.0; rows * n];
                            w.multiply(&q, &sa, rows, 0, panels, &mut out, 0, n);
                            close(&out, &want, 1e-4);
                            // A range of panels into a smaller buffer.
                            if panels > 2 {
                                let cols = n - 8;
                                let mut out = vec![0.0; rows * cols];
                                w.multiply(&q, &sa, rows, 1, panels, &mut out, 8, cols);
                                for r in 0..rows {
                                    close(&out[r * cols..(r + 1) * cols], &want[r * n + 8..(r + 1) * n], 1e-4);
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn attention_matches_the_definition() {
        let mut rng = Rng(9);
        for hd in [64, 128] {
            for len in [1usize, 2, 3, 4, 7, 33, 97, 300] {
                let (k, v) = (rng.halves(len * hd), rng.halves(len * hd));
                let q: Vec<Vec<f32>> = (0..4).map(|_| rng.floats(hd, 2.0)).collect();
                let want: Vec<Vec<f32>> = q
                    .iter()
                    .map(|q| {
                        let s: Vec<f32> = (0..len)
                            .map(|u| (0..hd).map(|i| q[i] * f16_to_f32(k[u * hd + i])).sum::<f32>() * 0.3)
                            .collect();
                        let mx = s.iter().copied().fold(f32::MIN, f32::max);
                        let e: Vec<f32> = s.iter().map(|s| (s - mx).exp()).collect();
                        let sum: f32 = e.iter().sum();
                        (0..hd).map(|i| (0..len).map(|u| e[u] / sum * f16_to_f32(v[u * hd + i])).sum()).collect()
                    })
                    .collect();
                if !on() {
                    return;
                }
                let mut o = vec![vec![9.0f32; hd]; 4];
                let [a, b, c, d] = &mut o[..] else { unreachable!() };
                attention([&q[0][..], &q[1], &q[2], &q[3]], &k, &v, len, hd, 0.3, [a, b, c, d]);
                for (o, w) in o.iter().zip(&want) {
                    close(o, w, 1e-4);
                }
                let [a, b, c, _] = &mut o[..] else { unreachable!() };
                a.fill(9.0);
                attention([&q[2][..], &q[3]], &k, &v, len, hd, 0.3, [a, b]);
                attention([&q[1][..]], &k, &v, len, hd, 0.3, [c]);
                close(&o[0], &want[2], 1e-4);
                close(&o[1], &want[3], 1e-4);
                close(&o[2], &want[1], 1e-4);
            }
        }
    }

    #[test]
    fn half_floats_match_the_portable_conversion() {
        let all: Vec<u16> = (0..=u16::MAX).filter(|h| h & 0x7c00 != 0x7c00).collect();
        let want: Vec<f32> = all.iter().map(|&h| f16_to_f32(h)).collect();
        let mut out = vec![0.0; all.len()];
        each!(from_f16_v(&all, &mut out), |()| assert!(out.iter().zip(&want).all(|(a, b)| a.to_bits() == b.to_bits())));
        let mut rng = Rng(3);
        let mut x: Vec<f32> = (0..40000).map(|_| f32::from_bits(rng.next() as u32)).filter(|x| !x.is_nan()).collect();
        x.extend([0.0, -0.0, 65504.0, 65519.0, 65520.0, 1e9, -1e9, 6e-8, 3e-8, 2.9e-8]);
        let want: Vec<u16> = x.iter().map(|&x| f32_to_f16(x)).collect();
        let mut out = vec![0; x.len()];
        each!(to_f16_v(&x, &mut out), |()| for i in 0..x.len() {
            assert!(f16_to_f32(out[i]) == f16_to_f32(want[i]) || !x[i].is_finite(), "{} {:x} {:x}", x[i], out[i], want[i]);
        });
    }

    #[test]
    fn vector_functions_match_the_definition() {
        let mut rng = Rng(5);
        for n in [1usize, 7, 16, 31, 64, 100, 640] {
            let (a, b) = (rng.floats(n, 3.0), rng.floats(n, 2.0));
            let h: Vec<u16> = b.iter().map(|&x| f32_to_f16(x)).collect();
            let dot: f32 = a.iter().zip(&b).map(|(a, b)| a * b).sum();
            let near = |want: f32| move |got: f32| assert!((got - want).abs() < 1e-2, "{got} {want}");
            each!(dot_v(&a, &b), near(dot));
            each!(dot_f16_v(&a, &h), near(dot));
            each!(sum_sq_v(&a), near(a.iter().map(|a| a * a).sum()));

            let sums: Vec<f32> = a.iter().zip(&b).map(|(a, b)| a + b).collect();
            let mut x = a.clone();
            each!(add_sum_sq_v(&mut x, &b), |got: f32| {
                close(&x, &sums, 1e-6);
                near(sums.iter().map(|a| a * a).sum())(got);
                x.copy_from_slice(&a);
            });

            let gated: Vec<f32> = a.iter().zip(&b).map(|(a, b)| a / (1.0 + (-a).exp()) * b).collect();
            each!(silu_mul_absmax_v(&mut x, &b), |got: f32| {
                close(&x, &gated, 1e-5);
                near(gated.iter().fold(0.0, |m, v| v.abs().max(m)))(got);
                x.copy_from_slice(&a);
            });

            let mx = a.iter().copied().fold(f32::MIN, f32::max);
            let total: f32 = a.iter().map(|a| (a - mx).exp()).sum();
            let soft: Vec<f32> = a.iter().map(|a| (a - mx).exp() / total).collect();
            each!(softmax_v(&mut x), |()| {
                close(&x, &soft, 1e-5);
                x.copy_from_slice(&a);
            });
        }
        assert!((fast_exp(-1.0) - (-1.0f32).exp()).abs() < 1e-6);
    }

    #[test]
    fn quantized_rows_keep_their_values() {
        let mut rng = Rng(11);
        for g in [16, 32, 48, 64] {
            let mut x = rng.floats(g * 4, 5.0);
            x[..g].fill(0.0);
            let w = rng.floats(g * 4, 1.0);
            let y: Vec<f32> = x.iter().zip(&w).map(|(x, w)| x * 0.5 * w).collect();
            let (mut q, mut sa) = (vec![1i8; g * 4], vec![1.0f32; 4]);
            let mut q2 = q.clone();
            each!(quantize_row_v(&y, g, &mut q, &mut sa), |()| {
                assert!(q[..g].iter().all(|&q| q == 0) && sa[0] == 0.0);
                for i in 0..g * 4 {
                    assert!((q[i] as f32 * sa[i / g] - y[i]).abs() <= sa[i / g] * 0.501);
                }
            });
            each!(norm_quantize_row_v(&x, 0.5, &w, g, &mut q2, &mut sa), |()| assert_eq!(q, q2));
        }
    }

    #[test]
    fn dense_matches_the_definition() {
        let mut rng = Rng(13);
        let (n, k) = (21, 40);
        let w = rng.halves(n * k);
        for m in [1, 3, 4, 6] {
            let a = rng.floats(m * k, 1.0);
            let mut want = vec![0.0; m * n];
            for (i, want) in want.iter_mut().enumerate() {
                *want = (0..k).map(|t| a[i / n * k + t] * f16_to_f32(w[i % n * k + t])).sum();
            }
            let mut out = vec![0.0; m * n];
            each!(dense_v(&w, n, k, &a, m, 0, n, &mut out), |()| close(&out, &want, 1e-5));
        }
    }

    /// `cargo test --release -- --ignored --nocapture speed`
    #[test]
    #[ignore = "a benchmark"]
    fn speed_of_the_products() {
        let mut rng = Rng(1);
        let (k, group) = (640, 64);
        for (n, copies) in [(640, 1), (1600, 24)] {
            for levels in [None, Some((127i8, 38i8))] {
                let bytes = n * k / if levels.is_some() { 4 } else { 2 };
                let w: Vec<u8> = (0..bytes * copies).map(|_| rng.next() as u8).collect();
                let scales = rng.halves(n * 10);
                for rows in [1, 2, 4, 32] {
                    let q: Vec<i8> = (0..rows * k).map(|_| (rng.next() % 255) as u8 as i8).map(|v| v.max(-127)).collect();
                    let sa = rng.floats(rows * 10, 1.0);
                    let mut out = vec![0.0; rows * n];
                    let mut best = f64::MAX;
                    for _ in 0..20 {
                        let t = std::time::Instant::now();
                        for c in 0..copies {
                            let w = Weights { w: &w[c * bytes..][..bytes], scales: &scales, n, k, group, mul: 1.0, levels };
                            w.multiply(&q, &sa, rows, 0, n / 8, &mut out, 0, n);
                        }
                        best = best.min(t.elapsed().as_secs_f64());
                    }
                    let macs = (rows * n * k * copies) as f64;
                    std::eprintln!("{} bit, {:5} KB, {rows:2} rows: {:.0} GMAC/s", if levels.is_some() { 2 } else { 4 }, bytes * copies / 1024, macs / best / 1e9);
                }
            }
        }
    }
}
