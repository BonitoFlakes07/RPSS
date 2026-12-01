h<!-- i! in my RPSS folder could you set up the things i need to create a game, its going to be a card game named "Rock Papers Scissors Shoot", just start up what i need and ill do the assets, its supposed to be a pixelated styled game im planning to do the backend in django and the frontend using tkinter. What you need to know:

Card Deck: 
    - It starts with a 52 card deck, where there are 12 copies of rock paper and scissors, and 4 wildcards. While there is another Stack of deck called the Crowns which can provide either be a buff or debuff for the players, this will have a count of 28 cards in this deck. crowns are passive like skills.
    
    Here are the crowns:

        - Crown of Greed (Buff) : loses the ability to draw every 2 turns but in return when they finally draw a card they can draw 1 card for each phases.
        - Crown of Charity (Debuff) : You give your Opponent 2 draw phases every 2 turns. 
        - Crown of Sloth (Buff) : Heals the player for 20 hp only for the turn it was drawn.(can overheal the player)
        - Crown of Diligence (Debuff) : Lose 5hp for the next 3 turns and gives it to the opponent.
        - Crown of Pride (Buff) : When this crown is in effect the damage from the gun is reduced 
        - Crown of Humility (debuff)

The Setup:
    - Players start with 100HP each and Recieve 6 cards for hte first turn. the first turn is detirmined by who calls the coin toss at the start of a match.
    
    There is no winning in this game only losers. The losing conditions are:
        - First player to reach 0 or less hp.
        - Whoever Forfeit the match
        - afk for 3 minutes
The Board:
    - The Board is comprised of these components:
        - The gunmen on the side: tho nonly the hand and the gun pointing at the players is visible.
        - The Players Cards: which is displayed on the front of the player, kinda like how its laid out in yu gi oh.
        - Opponents Cards: which is same as the players card but only the back is seen.
        - The RPS Deck: in the center of the table with the discard area on its left and the crown deck on its right.
        - The Discard area: where the cards that are in play will go.
        - The Crown deck: on the right of the RPS Deck.
        - The Trophy Display: This is where the Crown cards go, it is located on the right of each players table respectively its just a long area where you can line up the crowns you drew. the trophy display has a cap of 5 crowns, if you drew another one discard the first crown from the stack(First in First out)

The Mechanics:       
    - Players each take turns. and each turn has 3 phases. the draw phase, Battle phase and end phase. 
    
    > The draw phase:
       - During the draw phase the player in turn can select a deck to draw from, either from the RPS deck or the Crowns Deck. They only get to choose which one to draw from. However the Crowns Deck has a cooldown of 4 turns after they drew from it. and you can only draw from it 3 turns after the game has started. if the player draws a crown card the crown will be sent to the trophy display(The area in which the crowns are placed)

    > The Battle Phase:
        - During the battle phase the player can choose to skip the battle phase or not, once the player in turn initiates the battle phase both players must choose a card to put in play and after both players have confirmed the card they are playing they will battle. the losers takes a gunshot to the head while the player who won is rewarded by an additional draw phase during the end turn. if the players get a draw both players are shot by the gunman.

    > End phase:
        - The winner of the battle phase can have this phase as an additional Draw phase. meaning it can reduce their crown deck cooldown by one turn, and the crown effects can trigger durint the end phase -->

## Run the local starter

Open two PowerShell terminals in the RPSS folder. On this machine, use
the installed Python executable directly because the Python launcher
doesn't detect it.

In the first terminal:

```powershell
$pythonExe = "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
& $pythonExe -m pip install -r requirements.txt
& $pythonExe manage.py migrate
& $pythonExe manage.py runserver 127.0.0.1:8000
```

In the second terminal:

```powershell
$pythonExe = "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe"
& $pythonExe desktop.py
```

Call the coin toss to start a match against the CPU. Click a card to play it
when the board prompts you. Django owns the match state, which resets when
the server restarts.

The design document's 52-card distribution takes precedence over the early
counts above. This starter implements the core duel and Crown draws, trophy
rotation, cooldowns, all 14 Crown effects. The match has a three-minute inactivity timer. Manual hand-limit discards are future work. The CPU can
challenge you on its turn. The board uses editable placeholder sprites in
`desktop.py`.


## Warehouse presentation

The lobby opens with **Offline Play**, **Online Play**, and **Crown Collection**. The collection shows all 14 Crown designs and their effects. The match animates the coin toss, card
draws, and battle reveals. Restart Django after updating the game files.

Offline Play starts a CPU duel on the local server. Online Play lets two local clients pair with a room code for the coin toss. The server randomly chooses who calls, and both clients see who would play first. The online duel itself is still unavailable.

During the draw phase, click a glowing deck to draw. During battle, drag a
card from your hand into the battle slot. The reveal shows the clash result
before the shot effect plays.

Base clash damage now rolls 5, 7, 10, 12, or 15 HP. Wrath adds 5 damage
and Pride reduces damage by 5, with a 3 HP minimum. Click the discard
pile to inspect RPS and Crown discards currently available for reshuffling.

## Local accounts

Use the profile icon in the lobby's top-right corner to register, sign in, or sign out. Offline Play
also works as a guest. Accounts are stored in the local SQLite database.
Reopening the desktop app starts a new sign-in session.
