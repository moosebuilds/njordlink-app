# The NjordLINK iPhone app

One app for everybody. It holds no boat of its own except a pretend one, and it never needs a new build when a boat's page changes.

| Who opens it | What they get |
|---|---|
| Anybody | A pretend boat (`../app/web`, packed inside the app). No sign-in, no internet |
| An owner whose agent made a page | They sign in to Viam and that page opens: `https://njordlink_<their namespace>.viamapplications.com` |
| An owner with a box and no page | They sign in and the standard page reads their box |

**How it finds the boat.** The app opens the start page (`start/`), which Viam hosts. Viam signs the person in and leaves their sign-in with the page. The page asks their account for its machines and whether their organisation has a `njordlink-app`, then tells the app what to open. The app remembers it. With the standard page it asks again each time, in case an agent has made a page since. A machine the page isn't sure of is always listed or offered, never dropped.

**What the app adds to a page:** the phone's own glass menu, fed by the page's list of sections; "Change boat" under More, and on a long press of the app's icon; sign-in pages kept clear of the clock; other websites sent to Safari; and a plain screen when a page can't be reached. Only a boat's page is listened to, and only the start page can name another.

- **Build it** on a Mac: `xcodegen`, then open `NjordLINK.xcodeproj` and run it on a simulator. `../app` has to be beside this folder.
- **The start page** is `StartPage` in `project.yml`. To try another, launch with `-start <address>`. `start/publish.py` hands it to Viam. Without `--anyone` it opens only for people in the publisher's own organisation.
- **A real phone** needs signing, which is off in `project.yml` until it's decided whose name the app goes out under.

**Not settled:** Apple may refuse an app that is mostly web pages (guideline 4.2), and whoever publishes it answers for every page it opens (4.7). The start page's sign-in runs out after a while; opening the app again renews it.
