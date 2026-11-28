# State

- `open/`: work not yet reconciled: side-effect checkpoints, original receipts. Kept until reconciled, because
  finishing or undoing work without repeating it depends on them.
- `closed/`: reconciled runs and logs. Disposable.
