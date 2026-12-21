# The send/delete word list against real labels: what must ask (yes) and what must not (no). Reads the regex from the source.
# 'Forwarding address' still asks (forward + ing): accepted, asking too often is the safe side.
import re, os
pat = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../native/DesktopAgent.cs')).read()
m = re.search(r'Regex\(\s*@"(.*?)",\s*System.Text.RegularExpressions.RegexOptions.IgnoreCase', pat, re.S).group(1)
rx = re.compile(m, re.I)
def words(s): return re.sub(r"[_\-.]+", " ", re.sub("([a-z0-9])([A-Z])", r"\1 \2", s)).replace("'", "")
yes = ["Send", "SendButton", "btnSend", "send_btn", "Sending", "Delete", "Deletes", "Deleted", "Remove", "Pay now", "Submit", "Submitted", "Approve", "Approval", "Sign", "Sign in", "Post", "Call", "Dial", "Run", "Reply", "Forward", "Don't Save", "Overwrite", "Replace All", "Upload", "Print", "Log out", "Refund", "Format drive", "Terminate", "Uninstall"]
no = ["Modal dialog", "Calendar", "Callback", "Signal", "Postpone", "Payload", "Running", "Runtime", "Format", "Word Wrap", "Edit", "View", "Help", "Text Editor", "Signature line"]
bad = [w for w in yes if not rx.search(words(w))] + ["NO:" + w for w in no if rx.search(words(w))]
print("ok" if not bad else bad)
