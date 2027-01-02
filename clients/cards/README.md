# Open UX cards

An add-on for Claude Code that shows the person what Open UX gave their agent. When the agent calls `start` on the local trial server, the ask and the pack appear as cards in the chat: rules with the sources' exact words, paged examples, layout questions and components. When it calls `note`, the harness verdict appears the same way: which citations and rationales the agent read, which it followed and what shows it, and which it skipped and why.

It reads the card file that the trial server (`python -m open_ux trial`) writes, keeps the data in the session, and sends nothing anywhere. Without the trial server it does nothing.

Run it from this folder with `claude --plugin-dir clients/cards`. Check it with `claude plugin validate clients/cards` and `claude plugin test clients/cards`.
