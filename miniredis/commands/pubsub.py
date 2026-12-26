"""Publish and subscribe: messages that are passed on, never stored."""

from ..protocol import (
    Raw,
    encode,
)
from .registry import command


@command("SUBSCRIBE", 1, while_subscribed=True, in_transaction=False)
def subscribe(server, client, args):
    replies = []
    for channel in args:
        server.subscribers.setdefault(channel, set()).add(client)
        client.channels.add(channel)
        replies.append(encode([b"subscribe", channel, len(client.channels)]))
    return Raw(b"".join(replies))


@command("UNSUBSCRIBE", 0, while_subscribed=True, in_transaction=False)
def unsubscribe(server, client, args):
    replies = []
    for channel in args or list(client.channels) or [None]:
        server.unsubscribe(client, channel)
        replies.append(encode([b"unsubscribe", channel, len(client.channels)]))
    return Raw(b"".join(replies))


@command("PUBLISH", 2, 2)
def publish(server, client, args):
    channel, message = args
    receivers = list(server.subscribers.get(channel, ()))
    payload = encode([b"message", channel, message])
    for receiver in receivers:
        server.send(receiver, payload)
    return len(receivers)
