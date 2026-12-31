from pathlib import Path
import yaml


# ============================================================
# STEP 1: DEFINE SKILL DIRECTORIES
# ============================================================

# Original NeuralCode ki tarah do locations support karenge.
#
# Project-level skills:
# Sirf current project ke liye available hongi.
#
# User-level skills:
# User ke multiple projects mein available hongi.

SKILL_DIRS = [
    Path.home() / ".agents" / "skills",
    Path.cwd() / ".agents" / "skills",
]


# ============================================================
# STEP 2: DISCOVER AVAILABLE SKILLS
# ============================================================

def find_skills():

    # Discovered skills ki information store karne
    # ke liye empty dictionary.

    skills = {}

    # Dono directories mein skills search karenge.

    for directory in SKILL_DIRS:

        # glob() specified pattern se files search karta hai.
        #
        # */SKILL.md ka matlab:
        # Har immediate subfolder ke andar SKILL.md dhundo.
        #
        # sorted() consistent ordering maintain karta hai.

        for path in sorted(directory.glob("*/SKILL.md")):

            try:

                # Markdown file ka content read karna
                content = path.read_text(encoding="utf-8")

                # YAML frontmatter check karna
                if not content.startswith("---"):
                    continue

                # Markdown file ko three parts mein split karna
                #
                # Part 1: Opening delimiter se pehle
                # Part 2: YAML metadata
                # Part 3: Actual instructions

                _, frontmatter, body = content.split("---", 2)

                # YAML metadata ko Python dictionary
                # mein convert karna

                metadata = yaml.safe_load(frontmatter)

                # Invalid metadata ko skip karna
                if not isinstance(metadata, dict):
                    continue

                # Skill ka naam aur description extract karna
                name = metadata.get("name")
                description = metadata.get("description")

                # Dono fields valid strings honi chahiye
                if not isinstance(name, str):
                    continue

                if not isinstance(description, str):
                    continue

                name = name.strip()

                # Extra spaces aur newlines remove karna
                description = " ".join(description.split())

                if not name or not description:
                    continue

                # Skill registry mein metadata aur path store karo.
                # Full instructions abhi LLM ko nahi bhej rahe.

                skills[name] = {
                    "description": description,
                    "path": path
                }

            except (OSError, ValueError, yaml.YAMLError):

                # Invalid skill ki wajah se poora agent
                # crash nahi hona chahiye.

                continue

    return skills


# ============================================================
# STEP 3: INITIALIZE SKILL REGISTRY
# ============================================================

# Agent startup par available skills discover karna.
# Har LLM call par directory scan karne ki zarurat nahi.

SKILLS = find_skills()


# ============================================================
# STEP 4: GENERATE SKILLS PROMPT
# ============================================================

def skills_prompt():

    # Agar koi skill available nahi hai
    if not SKILLS:
        return "No skills available."

    # Sirf skill names aur descriptions system prompt
    # mein inject karenge.

    return "\n".join(
        f"- {name}: {skill['description']}"
        for name, skill in SKILLS.items()
    )


# ============================================================
# STEP 5: READ COMPLETE SKILL
# ============================================================

def read_skill(name: str) -> str:

    # Check karo requested skill exist karti hai ya nahi

    if name not in SKILLS:
        return f"Error: Skill '{name}' not found."

    # Registry se skill file ka path retrieve karna

    path = SKILLS[name]["path"]

    try:

        # Ab complete SKILL.md read karke return karenge.
        # Agentic loop is result ko LLM ko wapas bhejega.

        return path.read_text(encoding="utf-8")

    except (OSError, UnicodeError) as error:

        return f"Error reading skill: {error}"