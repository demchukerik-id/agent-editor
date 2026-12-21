
# Created by the Composio CLI installer.
# Bash reads this file instead of ~/.profile in login shells.
if [ -f "$HOME/.profile" ]; then
    . "$HOME/.profile"
fi

# Composio CLI
export PATH="$HOME/.local/bin:$PATH"
