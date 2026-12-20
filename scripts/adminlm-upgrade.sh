#!/bin/bash
# AdminLM upgrade helper — check for and install updates.
#
# BACKLOG #81 — MVP customer-facing upgrade path. Run from the install dir
# after a fresh install:
#
#   ~/adminlm/adminlm-upgrade             # check only — exit 0/1
#   ~/adminlm/adminlm-upgrade --install   # check + show what's new + apply
#   ~/adminlm/adminlm-upgrade --yes       # skip the apply prompt
#   ~/adminlm/adminlm-upgrade --rollback  # restore the previous install
#   ~/adminlm/adminlm-upgrade --help
#
# Source of truth: scripts/adminlm-upgrade.sh in the cloned repo, copied
# here by bootstrap.sh on every run. Exit codes:
#   0  up to date, OR upgrade applied, OR rollback applied
#   1  update available (in check mode), OR a non-fatal warning
#   2  bad arguments
#   3  no AdminLM install found
#   4  fetch failed / offline
#   6  pull diverged — local modifications would be overwritten
#
# Set ADMINLM_REPO / ADMINLM_BRANCH to override defaults.

set -euo pipefail

# ----- Configuration -----
ADMINLM_REPO="${ADMINLM_REPO:-https://github.com/rylanddufour/adminlm.git}"
ADMINLM_BRANCH="${ADMINLM_BRANCH:-main}"
EXPECTED_PATH="$HOME/adminlm"
VERSION_FILE="VERSION"
SCRIPT_NAME="$(basename "$0")"

# ----- Colors -----
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'
log_info()    { echo -e "${BLUE}[INFO]${NC} $1" >&2; }
log_success() { echo -e "${GREEN}[OK]${NC}   $1" >&2; }
log_warn()    { echo -e "${YELLOW}[WARN]${NC} $1" >&2; }
log_error()   { echo -e "${RED}[ERROR]${NC} $1" >&2; }

usage() {
    sed -n '4,14p' "$0" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

# ----- Argument parsing -----
MODE="check"           # check | install | rollback
ASSUME_YES=false
while [[ $# -gt 0 ]]; do
    case "$1" in
        --install|-i)  MODE="install"; shift ;;
        --yes|-y)      ASSUME_YES=true; shift ;;
        --rollback|-r) MODE="rollback"; shift ;;
        --check)       MODE="check"; shift ;;
        -h|--help)     usage 0 ;;
        *)             log_error "Unknown argument: $1"; usage 2 ;;
    esac
done

# ----- Path detection -----
if [[ ! -d "$EXPECTED_PATH" ]]; then
    log_error "No AdminLM install found at $EXPECTED_PATH."
    log_error "Run the bootstrap first:"
    log_error "  curl -fsSL https://raw.githubusercontent.com/rylanddufour/adminlm/main/bootstrap.sh \\"
    log_error "    | bash -s -- --api-key ... --provider openrouter"
    exit 3
fi

# ----- Read local + remote versions -----
# Sets globals: INSTALLED_VERSION, INSTALLED_HEAD, INSTALLED_COMMIT_DATE,
# REMOTE_VERSION, REMOTE_HEAD, REMOTE_COMMIT_DATE
get_versions() {
    cd "$EXPECTED_PATH"
    INSTALLED_VERSION="$(cat "$VERSION_FILE" 2>/dev/null || echo "")"
    INSTALLED_HEAD="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
    INSTALLED_COMMIT_DATE="$(git log -1 --format=%cd --date=short 2>/dev/null || echo unknown)"

    if ! git fetch origin "$ADMINLM_BRANCH" --quiet 2>/dev/null; then
        # Re-check whether the local tree IS up-to-date against what we last fetched.
        if git rev-parse --verify --quiet "origin/$ADMINLM_BRANCH" >/dev/null; then
            log_warn "git fetch failed (offline?). Comparing against last fetched origin/$ADMINLM_BRANCH."
        else
            log_error "git fetch failed and no prior fetch available. Aborting."
            exit 4
        fi
    fi
    REMOTE_VERSION="$(git show "origin/$ADMINLM_BRANCH:$VERSION_FILE" 2>/dev/null || echo "")"
    REMOTE_HEAD="$(git rev-parse --short "origin/$ADMINLM_BRANCH" 2>/dev/null || echo unknown)"
    REMOTE_COMMIT_DATE="$(git log -1 --format=%cd --date=short "origin/$ADMINLM_BRANCH" 2>/dev/null || echo unknown)"
}

# ----- Display -----
print_status() {
    echo "============================================"
    echo "  AdminLM upgrade check"
    echo "============================================"
    echo "  Install path:        $EXPECTED_PATH"
    echo "  Installed VERSION:   ${INSTALLED_VERSION:-(none)}"
    echo "  Installed HEAD:      $INSTALLED_HEAD ($INSTALLED_COMMIT_DATE)"
    echo "  Available VERSION:   ${REMOTE_VERSION:-(unable to fetch)}"
    echo "  Available HEAD:      $REMOTE_HEAD ($REMOTE_COMMIT_DATE)"
    echo ""
}

print_changes() {
    log_info "Commits between installed and available (max 20):"
    git log --oneline "${INSTALLED_HEAD}..origin/${ADMINLM_BRANCH}" 2>/dev/null | head -20 || true
    echo ""
    log_info "Files changed (top 30):"
    git diff --stat "${INSTALLED_HEAD}..origin/${ADMINLM_BRANCH}" 2>/dev/null | tail -30 || true
    echo ""
}

# Files bootstrap.sh legitimately mutates on the host. A local change to
# one of these is bootstrap's own doing, not a customer edit. The pre-flight
# backs them up and resets them so `git pull --ff-only` can fast-forward
# cleanly; bootstrap re-applies the substitution when it runs after the
# pull. ANY other modified tracked file aborts with exit 6.
BOOTSTRAP_OWNED_FILES=( "config/prometheus.yml" )

# Pre-flight dirty-tree guard (BACKLOG #101 / #103).
# Backs up + resets bootstrap-owned dirtied files; aborts on any other.
preflight_dirty_tree() {
    local modified
    modified=$(git status --porcelain --untracked-files=no 2>/dev/null | awk '{print $2}' | grep -v '^$' || true)
    [ -n "$modified" ] || return 0

    local f keep=() owned=()
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        local is_owned=false o
        for o in "${BOOTSTRAP_OWNED_FILES[@]}"; do
            if [ "$f" = "$o" ]; then
                is_owned=true
                break
            fi
        done
        if $is_owned; then
            owned+=("$f")
        else
            keep+=("$f")
        fi
    done <<< "$modified"

    if [ ${#keep[@]} -gt 0 ]; then
        log_error "Working tree has local modifications that are NOT bootstrap-managed:"
        printf '    %s\n' "${keep[@]}" >&2
        log_error "Refusing to upgrade — these would conflict with the update."
        log_error "Review them (cd $EXPECTED_PATH && git diff) and either commit, stash, or discard them."
        exit 6
    fi

    if [ ${#owned[@]} -gt 0 ]; then
        local stash_dir="$EXPECTED_PATH/.adminlm-upgrade-backups/$(date +%Y%m%d-%H%M%S)"
        mkdir -p "$stash_dir" 2>/dev/null || stash_dir=""
        for f in "${owned[@]}"; do
            if [ -n "$stash_dir" ]; then
                mkdir -p "$stash_dir/$(dirname "$f")" 2>/dev/null || true
                cp -a "$f" "$stash_dir/$f" 2>/dev/null || true
            fi
            log_info "Local change to $f is bootstrap-managed; backing it up and resetting for the update"
            git checkout -- "$f" 2>/dev/null || true
        done
        if [ -n "$stash_dir" ]; then
            log_info "Backup of previous local state: $stash_dir"
        fi
        log_info "bootstrap.sh re-applies host-specific values after the update."
    fi
    return 0
}

# Run bootstrap.sh unattended. stdin is closed so any stray prompt fails
# fast instead of hanging, and --non-interactive is passed when the
# bootstrap on disk understands it.
run_bootstrap() {
    if grep -q -- '--non-interactive' bootstrap.sh 2>/dev/null; then
        bash bootstrap.sh --non-interactive < /dev/null
    else
        bash bootstrap.sh < /dev/null
    fi
}

# ----- Backup state before upgrade -----
backup_state() {
    if [[ -n "$INSTALLED_VERSION" && -f "$VERSION_FILE" ]]; then
        cp -f "$VERSION_FILE" "${VERSION_FILE}.bak"
    fi
    # Record pre-upgrade HEAD so --rollback can reset to it.
    git rev-parse HEAD > "$EXPECTED_PATH/.git/HEAD.pre-upgrade" 2>/dev/null || true
    log_info "Backed up VERSION → VERSION.bak and HEAD → .git/HEAD.pre-upgrade"
}

# ----- Apply the upgrade -----
apply_upgrade() {
    # Pre-flight: handle dirty tree BEFORE pulling. Bootstrap-owned files
    # are backed up + reset so the pull can ff; any other modification
    # aborts with exit 6 so we never silently overwrite customer edits.
    preflight_dirty_tree

    log_info "Pulling latest code (ff-only)..."
    if ! git pull --ff-only origin "$ADMINLM_BRANCH"; then
        log_error "git pull --ff-only failed. Local tree likely diverged from origin/$ADMINLM_BRANCH."
        log_error "Resolve with:"
        log_error "  cd $EXPECTED_PATH && git status"
        log_error "  cd $EXPECTED_PATH && git stash       # if you have local changes"
        log_error "  cd $EXPECTED_PATH && git rebase origin/$ADMINLM_BRANCH"
        exit 6
    fi

    log_info "Re-running bootstrap to apply any new components..."
    run_bootstrap
    log_success "Upgrade complete."
    log_info "New VERSION: $(cat "$VERSION_FILE" 2>/dev/null || echo '(missing)')"
    log_info "New HEAD:    $(git rev-parse --short HEAD)"
}

# ----- Rollback to the pre-upgrade state -----
apply_rollback() {
    if [[ ! -f "${VERSION_FILE}.bak" && ! -f "$EXPECTED_PATH/.git/HEAD.pre-upgrade" ]]; then
        log_error "No VERSION.bak or .git/HEAD.pre-upgrade found — cannot rollback."
        exit 1
    fi
    log_warn "Rolling back to previous install"
    if [[ -n "$INSTALLED_VERSION" ]]; then
        log_info "Previous VERSION: $INSTALLED_VERSION"
    fi
    if ! $ASSUME_YES; then
        read -rp "Continue? [y/N] " ans
        [[ "${ans:-N}" =~ ^[Yy]$ ]] || { log_info "Aborted."; exit 0; }
    fi
    if [[ -f "$EXPECTED_PATH/.git/HEAD.pre-upgrade" ]]; then
        local pre_sha
        pre_sha="$(cat "$EXPECTED_PATH/.git/HEAD.pre-upgrade")"
        log_info "Resetting to $pre_sha"
        git reset --hard "$pre_sha"
    else
        log_warn "No .git/HEAD.pre-upgrade ref — you'll need to reset manually."
    fi
    if [[ -f "${VERSION_FILE}.bak" ]]; then
        cp -f "${VERSION_FILE}.bak" "$VERSION_FILE"
    fi
    log_success "Rollback complete. Re-run bootstrap to restore previous services:"
    log_info "  cd $EXPECTED_PATH && bash bootstrap.sh"
}

# ----- Main -----
get_versions

print_status

if [[ -z "$REMOTE_VERSION" && -z "$REMOTE_HEAD" || "$REMOTE_HEAD" == "unknown" ]]; then
    log_error "Could not determine remote version. Aborting."
    exit 4
fi

# Same VERSION + same HEAD = up to date.
if [[ "$INSTALLED_VERSION" == "$REMOTE_VERSION" && "$INSTALLED_HEAD" == "$REMOTE_HEAD" ]]; then
    log_success "Already up to date (VERSION=$INSTALLED_VERSION, HEAD=$INSTALLED_HEAD)."
    exit 0
fi

# Local ahead of remote (dev tree ahead of main, e.g. on Ryland's box).
if [[ "$INSTALLED_HEAD" != "$REMOTE_HEAD" ]]; then
    local_ahead=$(git rev-list --count "origin/${ADMINLM_BRANCH}..HEAD" 2>/dev/null || echo "?")
    remote_ahead=$(git rev-list --count "HEAD..origin/${ADMINLM_BRANCH}" 2>/dev/null || echo "?")
    if [[ "$remote_ahead" == "0" ]]; then
        log_warn "Local tree is AHEAD of origin/$ADMINLM_BRANCH by $local_ahead commit(s)."
        log_warn "Nothing to pull from upstream. Run 'git push' if you intend to publish."
        exit 0
    fi
fi

# Update available.
if [[ -n "$INSTALLED_VERSION" && "$INSTALLED_VERSION" != "$REMOTE_VERSION" ]]; then
    log_warn "Update available: VERSION $INSTALLED_VERSION → $REMOTE_VERSION"
else
    log_warn "Update available: HEAD $INSTALLED_HEAD → $REMOTE_HEAD"
fi

print_changes

case "$MODE" in
    check)
        log_info "Run '$SCRIPT_NAME --install' to apply."
        exit 1
        ;;
    install)
        if ! $ASSUME_YES; then
            read -rp "Apply upgrade now? [y/N] " ans
            [[ "${ans:-N}" =~ ^[Yy]$ ]] || { log_info "Aborted."; exit 0; }
        fi
        backup_state
        apply_upgrade
        ;;
    rollback)
        apply_rollback
        ;;
esac
