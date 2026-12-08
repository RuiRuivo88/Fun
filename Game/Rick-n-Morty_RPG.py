import random

# Expanded Enemies List
ENEMIES = [
    {"Name": "Evil Morty", "HP": 100, "MaxHP": 100, "Attack": 12, "Defense": 8},
    {"Name": "Galactic Federation Trooper", "HP": 80, "MaxHP": 80, "Attack": 10, "Defense": 10},
    {"Name": "Cronenberg Monster", "HP": 120, "MaxHP": 120, "Attack": 15, "Defense": 5},
    {"Name": "Council of Ricks Member", "HP": 110, "MaxHP": 110, "Attack": 14, "Defense": 7},
    {"Name": "Mr. Meeseeks", "HP": 60, "MaxHP": 60, "Attack": 20, "Defense": 3},
    {"Name": "Parasite Imposter", "HP": 90, "MaxHP": 90, "Attack": 11, "Defense": 9},
    {"Name": "Zigerion Scammer", "HP": 70, "MaxHP": 70, "Attack": 8, "Defense": 15},
    {"Name": "Krombopulos Michael’s Clone", "HP": 100, "MaxHP": 100, "Attack": 16, "Defense": 7},
    {"Name": "Space Lich", "HP": 130, "MaxHP": 130, "Attack": 10, "Defense": 12},
    {"Name": "Cyborg Birdperson", "HP": 110, "MaxHP": 110, "Attack": 14, "Defense": 10},
    {"Name": "Gromflomite War Captain", "HP": 120, "MaxHP": 120, "Attack": 17, "Defense": 9},
    {"Name": "Dimension-Twisted Jerry", "HP": 85, "MaxHP": 85, "Attack": 20, "Defense": 5},
    {"Name": "Giant Interdimensional Spider", "HP": 140, "MaxHP": 140, "Attack": 13, "Defense": 8},
    {"Name": "Schmeckle Collector", "HP": 60, "MaxHP": 60, "Attack": 18, "Defense": 6},
    {"Name": "Squancher Assassin", "HP": 100, "MaxHP": 100, "Attack": 12, "Defense": 11},
    {"Name": "Rick’s Evil Clone", "HP": 120, "MaxHP": 120, "Attack": 18, "Defense": 6},
]

LUCKY_EVENTS = [
    "💥 LUCKY EVENT! The enemy accidentally activates a self-destruct sequence! 💀",
    "⚡ LUCKY EVENT! A wormhole opens, teleporting the enemy into an alternate doomed timeline! 💀",
    "🌀 LUCKY EVENT! A Time God rewinds the enemy’s existence back to the moment of its birth! 💀",
    "👽 LUCKY EVENT! The enemy is suddenly hired by an intergalactic company and quits fighting! 💀",
    "🚀 LUCKY EVENT! The enemy gets a promotion and is teleported to a boring desk job forever! 💀",
    "🎲 LUCKY EVENT! A cosmic dice roll decides the enemy was never supposed to exist! 💀",
    "🔥 LUCKY EVENT! A rogue meteor crashes down, obliterating the enemy instantly! 💀",
    "🔮 LUCKY EVENT! The enemy reads the Necronomicon and disappears into another dimension! 💀",
    "🍔 LUCKY EVENT! The enemy chokes on a SchmeckleBurger mid-fight! 💀",
    "⚙️ LUCKY EVENT! A glitch in reality deletes the enemy from the game! 💀",
]

CHARACTERS = {
    "Rick":  {"HP": 120, "Attack": 18, "Defense": 6,  "Special": "Portal Gun Blast"},
    "Morty": {"HP": 90,  "Attack": 12, "Defense": 10, "Special": "Schwifty Kick"},
}

ATTACKS = {
    "Portal Gun Blast": 5,
    "Schwifty Kick": 4,
    "Meeseeks Slap": 6,
}

DEFENSES = {
    "Dodge & Weave": 3,              # réduit chance de se faire toucher
    "Interdimensional Shield": 5,     # réduit dégâts
}

def roll_dice(sides=20):
    return random.randint(1, sides)

def random_encounter():
    return random.choice(ENEMIES).copy()

def create_character():
    print("\n🚀 Welcome to Interdimensional Rick & Morty D&D! 🚀")
    name = input("Enter your name: ")

    while True:
        try:
            print("\nChoose a character:")
            for i, char_name in enumerate(CHARACTERS.keys(), 1):
                print(f"{i}. {char_name}")
            choice = int(input("\nEnter the number of your character: ")) - 1
            character_name = list(CHARACTERS.keys())[choice]
            break
        except (IndexError, ValueError):
            print("Invalid choice, please try again.")

    stats = CHARACTERS[character_name].copy()
    stats["MaxHP"] = stats["HP"]  # ✅ indispensable
    return {"Name": name, "Character": character_name, **stats}

def combat(player, enemy):
    print(f"\n🚨 {enemy['Name']} appears! 🚨")

    while player["HP"] > 0 and enemy["HP"] > 0:
        print(f"{player['Name']} HP: {player['HP']}/{player['MaxHP']} | "
              f"{enemy['Name']} HP: {enemy['HP']}/{enemy['MaxHP']}")

        while True:
            action = input("\n1️⃣ Attack | 2️⃣ Special Attack | 3️⃣ Dodge | 4️⃣ Block | 5️⃣ Exit: ")
            if action in ["1", "2", "3", "4", "5"]:
                break
            print("Invalid option. Try again.")

        if action == "5":
            print("\n🚪 Exiting game. See you in another dimension! 🌌")
            raise SystemExit

        # --- PLAYER TURN ---
        if action in ["1", "2"]:
            attack_roll = roll_dice()
            if attack_roll == 20:
                print(random.choice(LUCKY_EVENTS))
                enemy["HP"] = 0
            elif attack_roll > 10:
                base = max(0, player["Attack"] - enemy["Defense"])
                if action == "2":
                    special_name = player["Special"]
                    base += ATTACKS.get(special_name, 0)
                    print(f"✨ Special used: {special_name} (+{ATTACKS.get(special_name, 0)})")
                enemy["HP"] -= base
                print(f"You hit {enemy['Name']} for {base} damage!")
            else:
                print("❌ You miss!")
        elif action == "3":
            print("🕺 You prepare to dodge (harder to hit this round).")
        elif action == "4":
            print("🛡️ You brace to block (reduced damage this round).")

        if enemy["HP"] <= 0:
            break

        # --- ENEMY TURN ---
        enemy_roll = roll_dice()

        # Dodge = augmente le seuil pour toucher
        dodge_bonus = DEFENSES["Dodge & Weave"] if action == "3" else 0
        hit_threshold = 10 + dodge_bonus

        if enemy_roll == 20:
            print(f"💀 LUCKY EVENT! {enemy['Name']} lands a perfect strike! You're vaporized!")
            player["HP"] = 0
            break
        elif enemy_roll > hit_threshold:
            damage = max(0, enemy["Attack"] - player["Defense"])

            # Block = réduit les dégâts
            if action == "4":
                damage = max(0, damage - DEFENSES["Interdimensional Shield"])
                print("🛡️ Block reduces the damage!")

            player["HP"] -= damage
            print(f"{enemy['Name']} hits you for {damage} damage!")
        else:
            print(f"✅ {enemy['Name']} misses!")

    return player["HP"] > 0

def main():
    player = create_character()
    while player["HP"] > 0:
        enemy = random_encounter()
        if not combat(player, enemy):
            break
    print("\nGame Over. Try again?")

if __name__ == "__main__":
    main()
