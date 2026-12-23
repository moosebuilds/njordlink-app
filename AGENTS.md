# AGENTS.md: how an AI agent uses this folder

You are an AI agent. "The owner" is the person you are working for.

## Start here: "Do you have a real box yet?"

If the owner asks you to set them up, ask them exactly that, and wait. Then read [box/README.md](box/README.md) and follow it.

- **"No."** Tell them: "Fine, I'll build you a pretend one. It runs the same software as a real box, and only the boat's wires are made up." Follow "If you haven't got a box".
- **"Yes."** Follow "If you have a box". Don't build a pretend one, and don't change any setting on theirs.

Work out what their computer is yourself. The commands are the same on a Mac, Windows and Linux, because everything runs in Docker. Then, in order:

1. **Look before you ask.** Run `docker version` and `docker compose version`. If Docker is missing, installing it is a Human step: it needs the owner's password and their yes to its terms. On Windows it may also need a restart.
2. **Human step: the Viam account.** The owner opens it themselves at https://app.viam.com, and picks their own password. Never choose one, never ask for it, and never accept terms for them. If they already have one, carry on.
3. **Human step: signing in.** `login` prints an address and then waits, so start it in the background, read what it printed, and give the owner the address. If you can't do that, ask them to run it in a terminal of their own. It stops by itself once they've said yes.
4. Run the rest yourself, one command at a time. A command that has something to settle exits 2 and says what. If it's the owner's to settle, such as which organisation, ask.
5. **The check decides.** PASS means the figures went from the wires, through Viam, and back. FAIL means stop and show it. UNCONFIRMED is right for a real box, and only the owner can turn it into a yes.
6. Give the owner http://127.0.0.1:8012/ and tell them what they're looking at: a pretend boat, or theirs.
7. **Ask before `publish`,** and read them what it says first. It makes the app's files public.

Never open, print or copy a key. They live in Docker's own store, and you don't need to see one. Never print where a real boat is.

Tell the owner what hasn't been tried, from the end of `box/README.md`. If something there breaks, show them, fix it in their copy, and say what you changed.

## The recipes

Each recipe is `recipes/<name>/RECIPE.md`; `llms.txt` lists them. Follow these rules in this order.

To change the app itself, follow `app/AGENTS.md` instead.

1. **Read the whole recipe before acting.** Read `RECIPE.md`, `LIMITS.md`, every file under `answer/` and `checks/`, and `pretend-boat/MESSAGE_SHAPE.md`. Tell the owner the recipe's stage in plain words.
2. **Detect first, then ask, then wait.** Find out what "Detect first" lists and say what told you. Ask every question that is left. Don't guess an answer.
3. **The walls are absolute.** Nothing relaxes a line under `## The walls`. If one blocks the work, stop and tell the owner which.
4. **Work in the owner's own copy.** Copy this whole folder to one called `my-boat` beside it, and change only the copy, because the recipes share `starter-screen/boat_reader.py`. If `my-boat` is already there, ask the owner before touching it.
5. **Adapt the worked answer.** Values marked "replace" belong to the pretend boat. Use the owner's.
6. **Run every check and show its output.** A check prints PASS, FAIL or UNCONFIRMED. UNCONFIRMED means there was nothing to compare with; never round it up to a pass.
7. **Stop after two failures.** Show the step, what you ran and both outputs.
8. **At a "Human step", stop and hand over.** Wait for the owner's word.
9. **End with "Before you hand back",** filled in.

## Running the pretend boat

Start it with `python3 pretend-boat/pretend_boat.py` and leave it running. If you are an agent, start it in the background and keep its process number so you can stop that one program.

To switch an event on, stop it and start it again with `--event low-battery`, `--event bilge-pump` or `--event dragging-anchor`. Use `--event` again for a second one. The same `--seed` gives the same boat.

If port 8765 is taken it says so and exits 2. Start it on another with `--port 8770`, and give every other program `--boat http://127.0.0.1:8770`.

## What a check tells you

Every check exits 0 on PASS and 1 on anything else.

| Result | When |
|---|---|
| PASS | The answer agrees with what the pretend boat says is true |
| FAIL | Something is wrong, missing or old; the line names it, and never gives a position |
| UNCONFIRMED | The boat did not answer, or it does not say what is true, as a real box won't, or something the check needs is missing |

## Moving to a real box

No recipe has done this. What a shop-bought box sends is UNMEASURED.

1. Get the owner's key from the maker, and keep it out of every file in this folder.
2. Save one real reply with its position already taken out. Don't open or print the raw one: whatever you read goes to your maker.

   ```
   <the command that asks the box> | python3 starter-screen/hide_position.py > real-reply.json
   ```

   Ask the owner to look through `real-reply.json` before you open it: a position under a name that doesn't say so can't be told from any other figure, and stays. Then compare it with `pretend-boat/MESSAGE_SHAPE.md`, name by name and unit by unit.
3. Change `read` in `starter-screen/boat_reader.py`, and only that, so it returns the shape. Use the time each reading was taken, not the time you asked.
4. Compare each tile with the boat's own displays, with the owner aboard. Until then every real figure is UNCONFIRMED.

## The form

Every recipe has a `README.md` and `LIMITS.md` for the owner and a `RECIPE.md` for you, whose eleven sections are always in the order of `TEMPLATE/RECIPE.md`. To write a new one, start from `TEMPLATE/`.
