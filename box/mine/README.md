# Your own programs

One folder for each, in the same shape as a connector's `module/`: `main.py`, `run.sh` and `requirements.txt`. The folder's name is small letters, numbers and dashes.

`example-lamp` is one to copy. It's a practice lamp that you can press in the app, with no real lamp behind it. Run this from the folder above, once the pretend box is going:

```
docker compose run --rm tools send mine/example-lamp
docker compose run --rm tools check
```

In a few minutes the app shows "Practice lamp". Send a program again to update it. Keep the example off a real box: leave it behind with `--skip example-lamp` when you `move`.

To take one off, delete it from the box's settings on Viam's site.

[AGENTS.md](../../AGENTS.md#write-a-program-for-something-that-isnt-in-the-list) tells your agent how to write one.
