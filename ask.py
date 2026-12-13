r"""Ask Chief questions yourself:  py ask.py ..\Mira\data\10000\shuttle"""
import re, sys
import chief

def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: py ask.py DATA_DIR")
    print("Loading...")
    store = chief.load(sys.argv[1])
    print("Ready. Leave the email empty to quit.")
    while True:
        login = input("\nEmail: ").strip()
        if not login:
            return
        time = input("Time, like 08:53: ").strip()
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time):
            print("Please type the time as HH:MM, for example 08:53.")
            continue
        text = input("Question (press Enter for 'Where should I go?'): ").strip()
        # So "I am at gate 4" and "im at gate 4" read the same as "I'm at Gate 4".
        text = re.sub(r"\bi\s*(?:am|['’]?m)\s+at\s+gate\b", "I'm at Gate", text, flags=re.I)
        chief.explain(store, dict(id="typed", org="TW", login=login, text=text or "Where should I go?",
                                        at=f"{chief.DAY}T{time}:00+05:30"))

if __name__ == "__main__":
    main()
