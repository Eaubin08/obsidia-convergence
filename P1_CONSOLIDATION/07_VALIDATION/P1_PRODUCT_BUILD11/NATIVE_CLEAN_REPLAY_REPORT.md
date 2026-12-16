# Clean native replay

`REPLAY_BUILD11.ps1` creates a fresh local clone without hard links, checks out committed HEAD detached, and runs BUILD10 generation there, then native BUILD10/11 tests and the exact BUILD07-09 regression. It never writes historical output or reads/starts the console. The targeted regression currently returns 263 PASS, 5 FAIL, 21 ERROR, 50 subtests PASS; replay exits nonzero while these remain.

The retained BUILD07-10 archive is verified at SHA-256 `e47a05d0c41802bbfcf3a395fc831a6f0a57484f8568182d8994d00e14c00e1a`.
