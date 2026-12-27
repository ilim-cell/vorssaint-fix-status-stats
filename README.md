# Vorssaint fix-status stats

<img src="https://raw.githubusercontent.com/ilim-cell/vorssaint-fix-status-stats/output/fix-status.svg" width="700" alt="Open issues not labelled, blocked bot runs and PRs merged since 2 December 2026">

Shows what [vorssaint/vorssaint-utils](https://github.com/vorssaint/vorssaint-utils) has missed since GitHub blocked `pull_request_target`, as described in [issue 5473](https://github.com/vorssaint/vorssaint-utils/issues/5473). This is not an official Vorssaint project.

- **Open issues not labelled:** issues named by a PR merged since the block that are still open and have no fix-status label. Some may be unlabelled for another reason.
- **Blocked bot runs:** `pull_request_target` runs of `issue-fix-status.yml` that ended as a startup failure.
- **PRs merged:** all PRs merged since the block.
- **Chart:** the unlabelled issues added up by the day their fix was merged.

The drawing style comes from [github.com/ilim-cell](https://github.com/ilim-cell). With Reduce Motion on, the graphic shows without the animation.

A workflow redraws the graphic about every 5 minutes and puts it on the `output` branch. Each run waits, then starts the next one. To stop it, disable **Update graphic** in the Actions tab and cancel the waiting run. It reads public data only. To draw it yourself, sign in to `gh` and run `python3 fix_status_stats.py`.
