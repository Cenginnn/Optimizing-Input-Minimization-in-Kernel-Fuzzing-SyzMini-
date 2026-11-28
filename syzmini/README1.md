# Consume: Static Syscall Influence Analysis

## Project Purpose
This project builds on the syzkaller `prog` package. It analyzes, for each
resource type, which syscalls produce and which syscalls consume that resource,
and derives the static influence matrix `Target.InfluenceMatrix`, which is used
to order calls in the consume stage.

## Original Code, Credit and License
- Original code: syzkaller project (https://github.com/google/syzkaller),
  licensed under the Apache License 2.0.
- The full license text is in `LICENSE` at the repository root. All derived
  code in this project is distributed under the same Apache 2.0 license.
- Starting commit: `<fill in the commit hash of the imported original code>`
- Files modified relative to the original code:
  - `prog/target.go`
  - `Makefile`
  - `Dockerfile`
  - `.gitignore`

## Environment (Pinned Versions)
- OS: Debian 12 (bookworm), kernel 6.1.x
- Compiler: Go 1.21.5
- Container runtime: Docker 24.x
- Go dependency versions are pinned by `go.mod` / `go.sum`; results do not
  depend on the host machine.

## Setup
Option 1, containerized (recommended):
```bash
docker build -t consume:1.0 .
docker run --rm consume:1.0
