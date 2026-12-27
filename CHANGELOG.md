# Changelog

## 27 December 2026

- Added: the ticket shop, an experiment about selling the same thing twice.
- Changed: the README uses simpler words, tables of the same width, and explains the project to a 10-year-old.
- Fixed: the badges are files of this repository and always load.

## 1.1.0, 26 December 2026

- Added: sets, sorted sets, transactions with `WATCH`, `RENAME`, `LTRIM`, `SPOP`. Now 80 commands.
- Added: a live dashboard, demo data, and a tool that explains the bytes of a command.
- Added: a crash drill, planted defects and four experiments.
- Changed: all waiting clients are answered together. With 50 clients, `GET` went from 30,864 to 75,949 per
  second, and `SET` with fsync before the reply from 6,296 to 36,799. A single client is a little slower.
- Changed: `INFO` has sections and counts hits, misses and the time of every command.
- Added: `NX`, `XX`, `GT` and `LT` for `EXPIRE` and its relatives.
- Fixed: a key could expire in the middle of a command.
- Fixed: a score that is too small for a number is refused and no longer becomes 0.

## 1.0.0, 25 December 2026

- First version: strings, lists, hashes, expiry, publish and subscribe, and a log that survives crashes.
