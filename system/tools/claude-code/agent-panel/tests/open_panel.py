"""Open the agent's side panel with no key press: a CDP user gesture in one of our extension pages (R6)."""
import sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import cdp_util as u


def open_panel(tab_id: int) -> str:
    sw = u.client(u.ext_sw())
    page = u.ev(sw, "chrome.tabs.create({url: chrome.runtime.getURL('sidepanel.html?opener=1'), active: false}).then(t => t.id)")
    sw.close()
    time.sleep(0.8)
    t = next(x for x in u.targets() if "opener=1" in x["url"])
    c = u.client(t)
    r = u.ev(c, f"chrome.sidePanel.open({{tabId: {tab_id}}}).then(() => 'opened', e => 'error: ' + e.message)", gesture=True)
    try:
        u.ev(c, f"chrome.tabs.remove({page})")  # closes this page, so the CDP socket drops
    except ConnectionError:
        pass
    return r


if __name__ == "__main__":
    print(open_panel(int(sys.argv[1])))
