# AGENTS.md: how an AI agent uses this folder

You are an AI agent. "The owner" is the person you are working for. Each recipe is `recipes/<name>/RECIPE.md`; `llms.txt` lists them. Follow these rules in this order.

This file is for the recipes. To change the app itself, follow `app/AGENTS.md` instead.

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
