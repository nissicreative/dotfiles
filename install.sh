#!/bin/bash

DOTFILES="$HOME/dotfiles"

# Symlink $1 (repo source) to $2 (target). Refuses to replace a real file or
# directory, since apps like Claude Code sometimes swap a symlink for a copy.
link() {
    local source="$1"
    local target="$2"

    if [ -e "$target" ] && [ ! -L "$target" ]; then
        echo "WARNING: $target is a real file, not a symlink. Skipping."
        echo "         Merge it into $source, delete it, and re-run."
        return
    fi

    mkdir -p "$(dirname "$target")"
    ln -sfn "$source" "$target"
}

echo "Creating symlinks..."

# ZSH
link "$DOTFILES/zsh/zshrc" "$HOME/.zshrc"
link "$DOTFILES/zsh/aliases.zsh" "$HOME/.oh-my-zsh/custom/aliases.zsh"

# Git
link "$DOTFILES/git/gitconfig" "$HOME/.gitconfig"
link "$DOTFILES/git/gitignore_global" "$HOME/.gitignore_global"

# Claude
link "$DOTFILES/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
link "$DOTFILES/claude/laravel-php-guidelines.md" "$HOME/.claude/laravel-php-guidelines.md"
link "$DOTFILES/claude/bricks-guidelines.md" "$HOME/.claude/bricks-guidelines.md"
link "$DOTFILES/claude/settings.json" "$HOME/.claude/settings.json"
link "$DOTFILES/claude/skills" "$HOME/.claude/skills"
link "$DOTFILES/claude/commands" "$HOME/.claude/commands"

# Copilot
link "$DOTFILES/copilot/skills" "$HOME/.copilot/skills"

# Tinkerwell
for theme in "$DOTFILES/tinkerwell/themes/"*.json; do
    link "$theme" "$HOME/.config/tinkerwell/themes/$(basename "$theme")"
done

# Make personal scripts executable
chmod +x "$DOTFILES/bin/"*

echo "Done!"
