# WordPress writes — load for a small live change to content, meta, options or one file

For core, plugin or theme updates use a full clone and staging, not this.

- **Raw versus filtered.** Read values from the database (`wp db query`, or `$wpdb->get_var`), not through `get_post_meta` or the REST API, which can filter, cache or cast them.
- **Slashes.** `update_post_meta`, `add_post_meta` and `wp_update_post` unslash their input. JSON or text with backslashes is altered unless passed through `wp_slash()`. Read back and compare bytes.
- **Page builders** keep their own copy of the content in meta (Elementor: `_elementor_data`, plus generated CSS). Changing `post_content` can succeed and change nothing on the page.
- **Serialized values** contain string lengths. Never edit them with SQL `REPLACE`; use `wp search-replace --dry-run` first, then without it.
- **Shop attributes.** Weight, class and unit fields can drive carriers and prices. Check one real cart after the change.
- **One file.** Download the live file, compare it with the repository, keep the original with its hash, run `php -l` on the new one, upload, download again and compare hashes.
- **Temporary PHP stubs.** Require a secret, default to check-only, refuse a second run with a marker, delete at the end and confirm the URL returns 404. In a function, declare `global $wpdb;`: without it the undo fails on its first line.
- **Caches.** Purge page, object and CDN cache, then check as an anonymous visitor.

Undo for a file is the original file; for data, the change set applied in reverse with the same guards.
