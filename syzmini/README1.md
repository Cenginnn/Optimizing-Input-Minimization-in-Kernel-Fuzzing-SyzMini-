# Syzkaller Static Resource Dependency Analysis
Student ID: 1240002653

## Project Purpose
This project extends the syzkaller source code to perform static analysis of syscall resource dependencies and construct a producer-consumer influence matrix.
In the matrix, `InfluenceMatrix[src][dst] = 1` means syscall `src` produces a resource consumed by syscall `dst`.
It supports fuzzing call sequence analysis and dependency graph mining.

## Original Code Attribution
- Upstream repository: https://github.com/google/syzkaller
- License: Apache-2.0
- Starting commit: [Fill in the original base commit hash here]
- List of modified files:
  1. `prog/prog.go`: Added static dependency analysis functions `AnalyzeStaticInfluence`, `calcTypeUsage`, `mergeDir`; added copyright and project annotation.
  2. `Makefile`: Added build, test and run targets.
  3. `Dockerfile`: Pinned environment versions for reproducible execution.
  4. `README.md`: Project documentation.
  5. `.gitignore`: Filter rules for the repository.

## Fixed Environment for Reproducibility
- Operating system: Ubuntu 22.04 LTS
- Kernel version: 5.15.0
- Go version: go1.21
- Dependencies: Full native dependencies of syzkaller

## Build and Run Instructions
### Local Build
```bash
make build
