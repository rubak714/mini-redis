# 🧪 Seven small adventures

Each one takes a few minutes and answers a question. The expected result is hidden, so guess first.

Start the server in one terminal: `python -m miniredis --aof data.aof`

**1. Is it really the Redis protocol?** Run `redis-cli -p 6380 ping`, then
`python -m miniredis.wire --send PING`.

<details><summary>What I should see</summary>

`PONG` both times. The second command also shows that the answer is only 7 bytes long.
</details>

**2. Does it survive a crash?** Save something with `redis-cli -p 6380 set name ada`. End the server
hard, on Linux and macOS with `pkill -9 -f miniredis`, on Windows by ending `python` in the Task Manager.
Start it again and ask for `name`.

<details><summary>What I should see</summary>

`"ada"`. When it starts, the server says how many commands it has loaded.
</details>

**3. What does the log look like?** Open `data.aof` in a text editor. Then run `redis-cli -p 6380 set x 1 ex 60` and look again.

<details><summary>What I should see</summary>

The command `SET x 1 PXAT` and a long number. The server does not save "in 60 seconds", because after a
restart nobody would know since when.
</details>

**4. What does a cut-off file do?** Stop the server, delete the last three characters of `data.aof`, and
start it again.

<details><summary>What I should see</summary>

A warning about an unfinished last write. The last change is gone, everything before it is there.
</details>

**5. Can two people sell the last ticket?** Run `redis-cli -p 6380 set tickets 1` and open two
`redis-cli -p 6380` windows. In both: `WATCH tickets`, then
`MULTI`, then `DECR tickets`. Then run `EXEC` in the first window and after that in the second.

<details><summary>What I should see</summary>

The first one gets `0`, the second one gets `(nil)`. Only one ticket was sold.
</details>

**6. What is a busy server doing?** Run `python -m miniredis.dashboard` and
`python -m scripts.demo_load`, each in its own terminal, and open <http://127.0.0.1:8080>. After a minute, run
`redis-cli -p 6380 bgrewriteaof`.

<details><summary>What I should see</summary>

Waves of commands, and a sudden drop in the size of the log.
</details>

**7. Do the tests really notice mistakes?** Change something in `miniredis/`, for example `+ 1` into `+ 2`,
and run the tests. Then change it back.

<details><summary>What I should see</summary>

At least one red test. If everything stays green, that is a real finding.
</details>

This is also the list for my own runs. When I have done one on my own computer, I add the date, a picture
and what surprised me here. Nobody else fills that in for me.
