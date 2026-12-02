# Local review branch commit-tree pattern scan

The three new local commit trees `e038eed`, `396527d` and `e6ab190` were separately scanned for private-key headers, common GitHub and AWS token shapes, MAC-address shapes, absolute macOS user paths and the user's provided device serial. The scans covered 2,152, 2,155 and 2,156 regular files respectively, with no files skipped for the 20 MiB per-file bound. None of those selected patterns matched. Aggregate results remain in a local simulator JSON file; the device serial is not reproduced here.

This scan covers commit tree file contents, not commit metadata, the seven earlier parent commits, all possible secrets, visual information in images, proprietary content or distribution rights. The user-facing review branch has not been pushed; the check is not an authorization to publish it. Existing public history and source provenance require separate consideration.
