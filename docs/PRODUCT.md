# Product

CheetCode is a multiplayer social deduction game for programmers. Players solve a coding problem together while one of them, the **imposter**, tries to blend in without knowing what the problem is.

## Purpose

CheetCode turns interview-style problem solving into a social game. Crewmates have to show they understand the problem without giving it away. The imposter has to work out what is being built from the code and the chat, then contribute convincingly. Reading other people's code, communicating intent, and spotting code that doesn't belong are what make you good at the game.

## Roles

| Role | Sees | Goal |
| ---- | ---- | ---- |
| **Crewmate** | The full problem: description, examples, constraints and test cases | Solve the problem and vote out the imposter |
| **Imposter** | Only the problem's topic tags and starter code | Avoid getting the most votes |

The imposter is chosen at random, and only the imposter is told their role.

## Game flow

A room holds 3 to 5 players. One player creates the room and shares its 6-character code. That player is the host and starts the game once enough players have joined.

1. **Briefing (30 seconds).** Players read what their role lets them see. The phase ends early when everyone marks themselves ready.
2. **Coding (5 minutes).** Players take 30-second turns editing one shared Python solution. Only the current player can type. Everyone else watches live. On their turn, a player can run the test cases. All players can chat at any time. At the end of each turn, the code is saved as a commit attributed to that player.
3. **Voting (2 minutes).** Coding ends when a test run passes every test case, or when time runs out. Players then review the commit history and each votes for one other player. The phase ends early once everyone has voted.
4. **Results.** The player or players with the most votes are voted out. **Crewmates win** if the imposter is among them. Otherwise the **imposter wins**.

A game is cancelled if the imposter leaves or if fewer than 3 players remain. When anyone else leaves, the game continues without them.

## Content

Problems are LeetCode-style, at Easy, Medium and Hard difficulty, and are solved in Python. The hidden test cases decide whether a solution is correct.
