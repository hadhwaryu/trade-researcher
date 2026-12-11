# Operational state storage

Public source code and private research data have different visibility and licensing requirements. A branch inherits the repository's visibility; the name `state` does not make it private.

Keep generated reports, market data, schedule records and account-specific configuration outside the public source repository. Individual data subscriptions may not permit public redistribution; confirm the applicable agreement before publishing any data. See [Massive market-data terms](https://massive.com/legal/market-data-terms-of-service). The Apache-2.0 source license does not grant a license to third-party market data.

## Migration (owner-controlled; do not activate without a backup)

1. Pause the remote publisher during the cutover. Keep local research available.
2. Create a dedicated private state repository. Back up the existing state branch in a private local clone, review its contents, and seed the private repository's `state` branch with the necessary current `schedule/` and `boards/` files. Do not transfer the original Git history into a new public repository.
3. In the source repository's Actions configuration, set `STATE_REPOSITORY` to the private repository's owner/name and set `STATE_REPOSITORY_TOKEN` to a scoped token with Contents read/write access to that private repository. Do not commit either credential value. Initialize the private `state` branch before enabling the publisher.
4. Set the Worker's existing `GITHUB_REPOSITORY` variable to the private state destination. Replace the dashboard's state read token with a token scoped to Contents read access only on the private repository. Verify access controls and a test read against the migrated state.
5. Verify the destination is private, the current boards/schedules match the reviewed snapshot, and the next scheduled publisher run writes only to the private repository. The workflow refuses a missing, public, or same-repository destination before it contacts data providers.
6. Only after verification, remove the obsolete public state ref and address its exposed historical data, forks and caches using GitHub's sensitive-data removal procedures where applicable. This is a separate operation; deleting a branch does not guarantee historical data is removed. Rotate any actual exposed credentials.

Rollback: keep the private backup; if verification fails, stop the publisher and correct configuration. Do not restore public vendor-data writes as a rollback.

The code changes alone do not create the private repository, provision credentials, migrate past data, or deploy the Worker. Those operations require the owner's authenticated repository and hosting access.
