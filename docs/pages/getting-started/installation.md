---
description: Install aiomt with pip on Linux, macOS or Windows, and check that it works.
---

# Installation

You need Python {{ python }} or newer. One command installs everything:

```bash
{{ install }}
```

Check it:

```bash
aiomt en ar "Good morning"
```

The first time, this downloads both languages. Then it prints `صباح الخير`.

That is all. The package has no dependencies, so no PyTorch, no CUDA and no account.

## With speech

To translate [videos and voices](../guides/speech.md) as well, install aiomt together with [aioasr](https://aioasr.pages.dev):

```bash
{{ install_speech }}
```

## Supported systems

| System | Processors |
| --- | --- |
| Linux with glibc 2.17 or newer, such as Ubuntu, Debian and Fedora | x86-64, ARM64 |
| Alpine Linux | x86-64, ARM64 |
| Windows 10 and 11 | x86-64, ARM64 |
| macOS 11 or newer | Apple silicon, Intel |

Any x86-64 processor works. Newer ones are faster, and [Performance](../guides/performance.md) shows how much.

On other systems pip builds the package from source. This needs [Rust](https://rustup.rs) and takes a few minutes.

## Models

The first two languages are a download of {{ pair_mb }} MB or less, and every further one adds {{ language_mb }} MB. They are kept in your cache folder.

[Models](../guides/models.md) shows where that is, how to change it, and how to prepare a machine without a network.

## From source

To work on the library itself, install Rust and run this in a clone of the [repository](https://github.com/AYMENJD/aiomt):

```bash
pip install maturin
maturin develop --release
```

Do not forget `--release`. Without it the engine is many times slower.
