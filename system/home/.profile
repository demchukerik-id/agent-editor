# ~/.profile: executed by the command interpreter for login shells.
# This file is not read by bash(1), if ~/.bash_profile or ~/.bash_login
# exists.
# see /usr/share/doc/bash/examples/startup-files for examples.
# the files are located in the bash-doc package.

# the default umask is set in /etc/profile; for setting the umask
# for ssh logins, install and configure the libpam-umask package.
#umask 022

# if running bash
if [ -n "$BASH_VERSION" ]; then
    # include .bashrc if it exists
    if [ -f "$HOME/.bashrc" ]; then
	. "$HOME/.bashrc"
    fi
fi

# set PATH so it includes user's private bin if it exists
if [ -d "$HOME/bin" ] ; then
    PATH="$HOME/bin:$PATH"
fi

# set PATH so it includes user's private bin if it exists
# npm's global bin (codex), bun (pinned-buddy) and smux (tmux-bridge). Login shells that are not interactive
# (setup-restore, agent tabs: bash -lc) skip ~/.bashrc, and without these found Windows' codex
# and bun, which cannot run in WSL (2026-11-03, after a reboot).
for d in "$HOME/.bun/bin" "$HOME/.npm-global/bin" "$HOME/.smux/bin"; do
    [ -d "$d" ] && PATH="$d:$PATH"
done

if [ -d "$HOME/.local/bin" ] ; then
    PATH="$HOME/.local/bin:$PATH"
fi
