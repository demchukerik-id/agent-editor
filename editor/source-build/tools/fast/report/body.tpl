<div class="wrap">
  <div class="hdr"><span class="hdr-title">Tempo · fast build loop</span><span class="rule"></span><span class="pill ok">from the session log · 2026-11-23</span><span class="pill">explainer</span><button class="btn" id="theme">dark</button></div>
  <section class="hero">
    <h1>Fast build loop</h1>
    <p>Edit → tested + staged in <span style="color:var(--cyan)">~2 min</span> instead of 5–6 · 71 min</p>
  </section>
  <nav class="toc"><a href="#ba"><span class="n2">1</span>before → after</a><a href="#path"><span class="n2">2</span>the session</a><a href="#time"><span class="n2">3</span>where the time went</a><a href="#steps"><span class="n2">4</span>each step</a></nav>
  <section id="ba">
    <div class="label"><span class="step">1</span>before → after</div>
    <h2 class="cap">What changed, measured</h2>
    <div class="ba">
      <div class="card"><span class="k">one round <small>seconds</small></span>
        <div class="two"><figure class="fig"><div class="num">5–6 min</div><div class="sub">build 239 · copy 23–60<br>wait 25 · record 30</div><figcaption>before</figcaption></figure><figure class="fig"><div class="num af">124 s</div><div class="sub">all steps + checks<br>72 s script-only</div><figcaption class="af">after</figcaption></figure></div></div>
      <div class="card"><span class="k">code build <small>seconds</small></span>
        <div class="two"><figure class="fig"><div class="num">183 s</div><div class="sub">77 translation re-read<br>33 maps · 9 compile</div><figcaption>before</figcaption></figure><figure class="fig"><div class="num af">24–42 s</div><div class="sub">identical output<br>0 s if code unchanged</div><figcaption class="af">after</figcaption></figure></div></div>
      <div class="card"><span class="k">tab-restore break <small>test output</small></span>
        <div class="two"><figure class="fig"><div class="out">no restart test

found on your live editor,
10 min after the install</div><figcaption>before</figcaption></figure><figure class="fig"><div class="out">restart setup <span class="f">FAIL</span>
 tab named "Testbird"
 saved in all 3 tab files
clean code: <span class="ok">5/5 OK</span></div><figcaption class="af">after</figcaption></figure></div></div>
    </div>
  </section>
  <section id="path">
    <div class="label"><span class="step">2</span>the session</div>
    <h2 class="cap">Who did what, minute by minute</h2>
    <div class="tl">%TIMELINE%<div class="ck in"><span><i style="background:var(--violet)"></i>writing code</span><span><i style="background:#8a8f98"></i>building / long runs</span><span><i style="background:var(--cyan)"></i>measuring / testing</span><span><i style="background:var(--red)"></i>problem found</span></div></div><div class="nums"><div data-tip="00:39 → 01:50"><b>71 min</b><span>total</span></div><div data-tip="+ Forge for answers and holds"><b>0</b><span>subagents</span></div><div data-tip="timed, profiled, proof and loop builds"><b>11</b><span>builds</span></div><div data-tip="motion recordings"><b>8</b><span>recordings</span></div><div data-tip="restart test runs"><b>~20</b><span>restart tests</span></div><div data-tip="your editor was never touched"><b>0</b><span>installs</span></div><div data-tip="warm compiler, WSL under fake home, flaky reads, queue race, early recording, odd video width"><b>6</b><span>problems</span></div><div data-tip="with Forge"><b>14</b><span>messages</span></div></div>
  </section>
  <section id="time">
    <div class="label"><span class="step">3</span>where the time went</div>
    <h2 class="cap">Minutes per phase</h2>
    <div class="bars"><div class="r"><span>Read + measure the old loop</span><span class="t"><i style="width:47%;background:var(--cyan)"></i></span><span class="v">9 min</span></div><div class="r"><span>Warm compiler · dead end</span><span class="t"><i style="width:63%;background:var(--red)"></i></span><span class="v">12 min</span></div><div class="r"><span>Profile + build fix</span><span class="t"><i style="width:37%;background:var(--violet)"></i></span><span class="v">7 min</span></div><div class="r"><span>Staging fix + test editor</span><span class="t"><i style="width:26%;background:var(--violet)"></i></span><span class="v">5 min</span></div><div class="r"><span>Patch check + the loop</span><span class="t"><i style="width:32%;background:var(--violet)"></i></span><span class="v">6 min</span></div><div class="r"><span>Restart test + flaky fixes</span><span class="t"><i style="width:100%;background:var(--violet)"></i></span><span class="v">19 min</span></div><div class="r"><span>Put the old bug back · 2×</span><span class="t"><i style="width:26%;background:var(--cyan)"></i></span><span class="v">5 min</span></div><div class="r"><span>Final runs + last proof</span><span class="t"><i style="width:42%;background:var(--cyan)"></i></span><span class="v">8 min</span></div></div>
  </section>
  <section id="steps">
    <div class="label"><span class="step">4</span>each step</div>
    <h2 class="cap">9 steps · click one for details</h2>
    <div class="steps">
      <details><summary><span class="n">1</span><span class="tm">00:39</span><span>Measured the old loop first: one build took 239 s</span><span class="tag test">measure</span></summary><div class="bd"><ul><li>Reset + patches 7 s, icons 4 s, code build 183 s, staging 45 s.</li><li>Copying the app to a test folder 23 s, then a fixed 25 s wait.</li></ul></div></details>
      <details><summary><span class="n">2</span><span class="tm">00:48</span><span>Tried keeping the compiler warm between builds: no gain</span><span class="tag bad">dead end</span></summary><div class="bd"><ul><li>A rebuild took as long as a cold one (262 s) and held 4.4 GB of memory.</li><li>So the time was not in the compiler. Stopped it and deleted the code.</li></ul></div></details>
      <details><summary><span class="n">3</span><span class="tm">00:59</span><span>Profiled the build: 110 of 183 s were wasted work</span><span class="tag test">measure</span></summary><div class="bd"><ul><li>77 s re-reading translation text 25 times, 33 s fixing debug maps that staging throws away. The compiler itself ~9 s.</li></ul></div></details>
      <details><summary><span class="n">4</span><span class="tm">01:03</span><span>Build fix: 183 s → 24 s, output identical</span><span class="tag code">code</span></summary><div class="bd"><ul><li>Translation results saved and reused; debug maps skipped. A small change to VS Code’s build tool, kept out of the shipped patches.</li><li>Every output file compared with a full build: no difference.</li></ul></div></details>
      <details><summary><span class="n">5</span><span class="tm">01:07</span><span>Staging 45 s → 8 s, one reused test editor ready in 6 s</span><span class="tag code">code</span></summary><div class="bd"><ul><li>The app-icon tool’s result is reused; the exe is byte-identical. Forge OK’d the change to Doc Hudson’s install tool.</li><li>One test editor folder instead of a new 560 MB copy each time; it waits until the window is drawn, not a fixed 25 s.</li></ul></div></details>
      <details><summary><span class="n">6</span><span class="tm">01:12</span><span>One command runs every step and every check</span><span class="tag code">code</span></summary><div class="bd"><ul><li>Save patch, build (only if code changed), stage, patch check, test editor, restart test, recordings, screenshot, hand over.</li><li>Patch check: patches must apply to a fresh copy and match the working code. Proven to fail on a broken patch, a mismatched one and an unsaved change.</li></ul></div></details>
      <details><summary><span class="n">7</span><span class="tm">01:17</span><span>Restart test built to Forge’s spec, flakiness fixed</span><span class="tag test">test</span></summary><div class="bd"><ul><li>Fake agent “Testbird” only, so a test tab can never attach to a real session. That fake setup broke WSL starts; fixed by using Windows’ own WSL first.</li><li>First version read the tabs too early and used tabs the editor restores by itself: flaky. Now tabs open the way real agent tabs do: 5/5 passes.</li></ul></div></details>
      <details><summary><span class="n">8</span><span class="tm">01:21</span><span>Forge’s condition: a broken build never reaches installs</span><span class="tag inst">safety</span></summary><div class="bd"><ul><li>The loop builds and stages in its own folders and hands over only after every check passes.</li><li>Put the 11-22 bug back twice: the restart test failed both times. Then removed it, file byte-identical.</li></ul></div></details>
      <details><summary><span class="n">9</span><span class="tm">01:42</span><span>Final: 124 s with a code change, 72 s script-only</span><span class="tag test">done</span></summary><div class="bd"><ul><li>Every check passed; the handed-over build equals the known-good one.</li><li>A last check found the recording started before the window settled; added a 3 s wait, two clean runs after.</li></ul></div></details>
    </div>
  </section>
</div>
