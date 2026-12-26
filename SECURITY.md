# 🔒 Security

The server has **no password and no encryption**. Whoever can reach the port can read, change and delete
everything.

- It listens only on `127.0.0.1`, so only programs on the same computer can connect. Please leave it like
  that.
- The dashboard is also reachable only from the same computer, and it cannot change anything.
- A web page could try to send commands to a local server, hidden in a normal web request. The server
  recognises `POST` and `Host:` and hangs up, as Redis does.
- Pieces of a command are limited: 512 MB for one text, 1,048,576 parts, 64 KB for one line.
- A pattern for `KEYS` cannot freeze the server with many stars.
- The log file contains all data in readable form.

There are no secrets in this repository, and the server needs none.

Found a problem? Please open an issue in this repository.
