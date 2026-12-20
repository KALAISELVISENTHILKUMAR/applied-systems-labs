# S3 Event Reconciler

Compare exported AWS S3 notifications before replaying them into an object index. Accepts S3 `Records` directly and nested SNS or Lambda SQS delivery envelopes. The order of records and uploads is the observed delivery order. This reports last seen changes, not authoritative current object state: exports can be incomplete, and deleting one version is not the same as deleting the key.

```sh
python lab.py s3-events.json
python -m unittest discover -v
```

It decodes S3 keys, compares hexadecimal sequencers per bucket/key, and reports duplicate deliveries, older arrivals and conflicting operations. Create/remove events only; a documented S3 test event is allowed but produces no changes. Use sanitized dumps. There is no AWS connection, replay write, or persistent reconciliation database.

Inspiration: [ForestShield](https://devpost.com/software/forestshield-aws-deforestation-detection). Format reference: [AWS event message structure](https://docs.aws.amazon.com/AmazonS3/latest/userguide/notification-content-structure.html).
