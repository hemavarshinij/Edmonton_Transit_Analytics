# 2-minute demo script

Live dashboard: https://edmonton-transit-analytics.streamlit.app
About 280 spoken words, which is close to 2 minutes at a calm pace. **[Brackets]** = what to show on screen.

---

### 0:00 to 0:20. The problem
**[Dashboard header with the four KPI tiles]**

"Hi, I'm Hemavarshini. Edmonton Transit publishes a live feed of where every bus is and how far off schedule it is. I wanted to answer a simple operations question: **where and when do buses run late, and which routes should be fixed first?** I collected one week of that feed, 2.38 million bus positions, and turned it into 28,708 stop visits."

### 0:20 to 0:35. The method, in one sentence
**[Point at the 'Stop visits' number]**

"One key step: the raw feed over-counts buses waiting at the start of a trip. So I counted each bus at each stop exactly once. Raw readings would have nearly tripled the lateness at the evening peak."

### 0:35 to 1:25. Three insights
**[Routes tab → Pareto chart]**

"Insight one: **lateness is concentrated.** Only 4.1% of stop visits are more than five minutes late, but just 10 of 219 routes cause 53.5% of them."

**[Routes tab → tick 'Only routes that are reliably late']**

"And these aren't small samples getting unlucky. Using 95% confidence intervals, 24 routes are reliably worse than the network average."

**[Time of day tab → late share by hour]**

"Insight two: **timing.** Lateness is about 1% before 7 a.m. and climbs to a peak of 8.6% at 7 p.m. The 3 to 8 p.m. window is where it matters."

**[Weekday vs weekend tab]**

"Insight three: weekends are slightly better, 3.2% versus 4.4% late. That gap is statistically significant, though it's based on one weekend."

### 1:25 to 1:45. Recommendation
**[Routes tab → top of the ranked list]**

"So my recommendation is: start schedule reviews with those 24 routes, beginning with the top 10, and focus on the 3 to 8 p.m. window. That targets over half of all late visits with under 5% of routes."

### 1:45 to 2:00. Limits
**[Method and limits tab]**

"To be honest about limits: it's one week of data, and the delay is the feed's own prediction. The feed says 61.5% of visits are early, but my GPS check couldn't confirm that, so I report it as feed-reported. I also re-checked every number in SQL, which caught and fixed one bug. Thanks for watching!"

---

## Recording with QuickTime (screen + voice)

1. **Prepare:** open the live dashboard in your browser, scroll to the top, and close other tabs and notifications (Focus mode: Control Centre → Focus → Do Not Disturb). Zoom the browser to about 110% (⌘+) so text is readable in the video.
2. **Practise once** out loud with a timer; trim words if you go over 2:10.
3. Open **QuickTime Player** → menu **File → New Screen Recording** (or press ⌘⇧5).
4. In the toolbar at the bottom: choose **Record Selected Portion** and drag the box around the browser window.
5. Click **Options** → under **Microphone** choose **MacBook Microphone** (otherwise there is no sound). Optional: **Show Mouse Clicks**.
6. Click **Record**, wait 2 seconds, then speak.
7. To stop: click the **stop button** (■) in the menu bar at the top of the screen, or press ⌘⌃Esc.
8. QuickTime opens the video. Use **Edit → Trim** (⌘T) to cut the silent start and end, then **File → Save** as `edmonton_transit_demo.mov`.
9. To share on LinkedIn or a resume: upload to YouTube as **Unlisted** or to Google Drive, and use that link. Don't commit the video to GitHub (it's large).

The first macOS recording may ask for **Screen Recording** permission: System Settings → Privacy & Security → Screen & System Audio Recording → turn on QuickTime Player, then restart QuickTime.
