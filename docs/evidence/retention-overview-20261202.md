# Retention overview, 2026-12-02

This note records a bounded retention pass. It is not a complete inventory of the current filesystem or a clearance to publish the branch.

## Local Git retention

The local branch `codex/blackwall-fast-retention-20261202` builds on the earlier sanitized review branch. It retains 20 recovered Python source snapshots and nine English document variants, together with provenance manifests. The source snapshot manifest associates the retained content with 818 historical paths; it does not mean that 818 separate files were committed. Original working files were left in place.

A comparison selected 47 main-worktree paths with index stat differences. Content from 33 matched a Git blob somewhere on the review branch. The remaining 14 did not match exactly; nine document variants were retained in the branch, while five were held because selected screening patterns need further interpretation. A match elsewhere does not establish equivalent paths or behavior. The main worktree also had 765 untracked paths when checked. These figures describe those checks, not a complete determination of every file's current status.

## Inventory and cleanup limits

The prior classification database contained 129,439 records in retained categories, 93,948 in hold categories, 21,360 in removed categories, and 15,789 in other categories. These are ledger records from an earlier inventory, not counts of files currently on disk. They can include duplicates, directories, Git objects, and entries already removed. The other categories include reference and rights reviews. A classification does not by itself establish redistribution rights or current file existence.

In this pass, 58 remaining cache candidates received bounded checks. Six initially matched their associated source, but subsequent filesystem and open-file checks timed out. No cache candidates were deleted in this pass. The remaining candidates had mismatches, errors, or read timeouts. Prior cleanup records are separate from this pass.

## Publication boundary

The repository is public. A bounded scan of 880 changed paths in the branch's current tree found no matches for four selected credential patterns. A broader sensitive-path and credential-assignment check timed out, and the entire branch history and redistribution rights have not been cleared. Therefore this local branch is not yet cleared for a public push. A clean result for selected patterns is not proof that content is safe to publish.

The two small `spin.bin` evidence files are described by earlier project records as synthetic timer controls. This pass did not independently reproduce them or establish their origin. Held material and unresolved reference or rights records remain available for later decisions; they were not deleted by this pass.

## Follow-up path and content classification

Of 765 untracked main-worktree paths, 40 also had the same path in the retention branch. Of the remaining 725, raw blob comparisons found 389 whose content existed elsewhere in the branch, 308 without a matching blob, and 28 read timeouts. A same-path check did not establish content equality; a same-blob check did not establish equivalent context or behavior. Originals were not removed.

Of 213 unmatched English-markdown candidates, 212 passed selected automated patterns and were retained as historical snapshots under `main-research-variants-20261202`. One matched a screening pattern and was held. The other 95 unmatched files and 28 timed-out files remain for later decisions. A follow-up current-tree scan found no selected sensitive filename or credential-assignment candidates in completed batches; four batches timed out. This is not publication clearance.

A subsequent content check of the 40 same-path files found 14 exact matches, 14 different files, and 12 read timeouts. The 14 different files were retained as 10 document snapshots and four Python source snapshots. Two additional Python files from the 95 unmatched files were also retained. The 93 other unmatched files, the one document held by the selected screen, and 40 timed-out files remain for later decisions. The retained Python snapshots passed syntax parsing; they were not executed as part of this pass.
