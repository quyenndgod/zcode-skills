#!/usr/bin/env bash
# Cai dat / cap nhat zcode-skills tren macOS / Linux.
# Dung: bash install.sh
# Hoac: curl -fsSL https://raw.githubusercontent.com/quyenndgod/zcode-skills/main/install.sh | bash
set -euo pipefail

REPO_URL="https://github.com/quyenndgod/zcode-skills.git"
REPO_DIR="$HOME/.zcode/skills-repo"
SKILLS_DIR="$HOME/.zcode/skills"
BRANCH="main"

command -v git >/dev/null 2>&1 || { echo "Khong tim thay git. Cai git truoc." >&2; exit 1; }

if [ -d "$REPO_DIR/.git" ]; then
  echo ">> Cap nhat repo: $REPO_DIR"
  git -C "$REPO_DIR" fetch origin "$BRANCH"
  git -C "$REPO_DIR" checkout "$BRANCH"
  git -C "$REPO_DIR" pull --ff-only origin "$BRANCH"
else
  if [ -d "$REPO_DIR" ] && [ -n "$(ls -A "$REPO_DIR" 2>/dev/null)" ]; then
    echo "$REPO_DIR da ton tai nhung khong phai git repo. Xoa hoac doi ten roi chay lai." >&2
    exit 1
  fi
  echo ">> Clone repo ve: $REPO_DIR"
  git clone --branch "$BRANCH" "$REPO_URL" "$REPO_DIR"
fi

mkdir -p "$SKILLS_DIR"
[ -d "$REPO_DIR/skills" ] || { echo "Khong thay thu muc skills trong $REPO_DIR" >&2; exit 1; }

for src in "$REPO_DIR"/skills/*/; do
  [ -d "$src" ] || continue
  name="$(basename "$src")"
  link="$SKILLS_DIR/$name"

  if [ -L "$link" ] && [ "$(readlink "$link")" = "${src%/}" ]; then
    echo "== $name: da lien ket san -> ${src%/}"
    continue
  fi
  if [ -e "$link" ] || [ -L "$link" ]; then
    backup="$link.bak-$(date +%Y%m%d-%H%M%S)"
    mv "$link" "$backup"
    echo "!! $name: da sao luu thu muc cu -> $backup"
  fi
  ln -s "${src%/}" "$link"
  echo "OK $name -> ${src%/}"
done

echo ""
echo "Xong. Skill da cai tai: $SKILLS_DIR"
echo "Cap nhat sau nay: chay lai lenh nay (hoac: git -C \"$REPO_DIR\" pull --ff-only)"
