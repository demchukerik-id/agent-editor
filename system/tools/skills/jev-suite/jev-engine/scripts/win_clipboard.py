"""Put text, and optionally HTML, on the Windows clipboard from WSL.

Google Sheets keeps its grid in a canvas and takes pasted content from the real
clipboard, so this is how a formatted block gets into a sheet without a Sheets
API key. HTML on the clipboard carries background colours, bold and links
straight into the cells; plain text alone pastes values only.
"""
import base64, subprocess, sys

PS = r"""
Add-Type -AssemblyName System.Windows.Forms
$text = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('%s'))
$html = %s
$data = New-Object System.Windows.Forms.DataObject
$data.SetData([System.Windows.Forms.DataFormats]::UnicodeText, $text)
if ($html -ne $null) {
  $h = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($html))
  $data.SetData([System.Windows.Forms.DataFormats]::Html, $h)
}
[System.Windows.Forms.Clipboard]::SetDataObject($data, $true)
Write-Output 'clipboard set'
"""


def cf_html(fragment: str) -> str:
    """Wrap an HTML fragment in the CF_HTML header Windows requires."""
    head = ("Version:0.9\r\nStartHTML:%09d\r\nEndHTML:%09d\r\n"
            "StartFragment:%09d\r\nEndFragment:%09d\r\n")
    pre = "<html><body>\r\n<!--StartFragment-->"
    post = "<!--EndFragment-->\r\n</body></html>"
    n = len(head % (0, 0, 0, 0))
    start_html = n
    start_frag = start_html + len(pre)
    end_frag = start_frag + len(fragment.encode("utf-8"))
    end_html = end_frag + len(post)
    return (head % (start_html, end_html, start_frag, end_frag)) + pre + fragment + post


def set_clipboard(text: str, html: str | None = None) -> str:
    b64 = base64.b64encode(text.encode("utf-8")).decode()
    if html is None:
        arg = "$null"
    else:
        arg = "'" + base64.b64encode(cf_html(html).encode("utf-8")).decode() + "'"
    script = PS % (b64, arg)
    r = subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-Command", script],
                       capture_output=True, text=True, timeout=120)
    out = (r.stdout or "").strip() + (r.stderr or "").strip()
    if "clipboard set" not in out:
        raise RuntimeError(f"clipboard not set: {out[:300]}")
    return out


if __name__ == "__main__":
    t = sys.stdin.read()
    print(set_clipboard(t, "<table><tr><td>" + t + "</td></tr></table>" if len(sys.argv) > 1 else None))
