"""
hobby_library.py: built-in knowledge about common hobbies.

Why this file exists:
  - Questions should talk about YOUR hobby ("How did practising chords feel?"), not
    "spending time on guitar".
  - Plans should be real practice steps for that hobby, getting harder each week.
  - This must work even with no internet / no AI key. When the AI (ai.py) is available it
    writes even more personal text, and this library is the safety net.

Each category has:
  keywords  -> words that identify the hobby ("guitar", "piano" -> music)
  activity  -> how we say "doing it" inside questions ({name} = the hobby's name)
  progress  -> what "progress" means for this hobby
  goals     -> example goals shown as one-tap suggestions
  minutes   -> a sensible default session length
  steps     -> 12 practice steps: 1-4 foundation, 5-8 building, 9-12 challenge
"""

import re

CATEGORIES = {
    "instrument": {
        "keywords": ["guitar", "piano", "keyboard", "violin", "ukulele", "drum", "flute", "sitar", "tabla",
                     "bass", "cello", "harmonium", "saxophone", "trumpet", "mridangam", "veena", "instrument"],
        "activity": "playing {name}", "progress": "your {name} playing",
        "goals": ["Play 3 full songs without stopping", "Learn to read basic notation", "Play along with a recording at full speed"],
        "minutes": 30,
        "steps": [
            "Tune up, then 10 minutes of slow finger warm-ups and basic posture check.",
            "Learn two basic chords or notes; switch between them slowly for 10 minutes.",
            "Practise a simple rhythm with a metronome at a slow speed (60 bpm).",
            "Play your first short melody or chord progression from start to end.",
            "Add one new chord or scale; practise clean changes at 70 bpm.",
            "Pick a song for your goal and learn its first section carefully.",
            "Record yourself playing for 1 minute and listen for mistakes.",
            "Learn the next section of your song; join it to the first part.",
            "Play the whole song slowly without stopping, even with small mistakes.",
            "Speed up the metronome by 10 bpm on the hardest part only.",
            "Play along with the original recording or a backing track.",
            "Goal check: perform '{goal}' once, start to finish, and note what's left.",
        ],
    },
    "singing": {
        "keywords": ["sing", "vocal", "voice", "karaoke", "riyaz"],
        "activity": "singing", "progress": "your voice and singing",
        "goals": ["Sing one song in tune from start to end", "Hold a note steadily for 10 seconds", "Record a song I'm proud of"],
        "minutes": 20,
        "steps": [
            "Breathing practice: 5 minutes of slow belly breaths, then gentle humming.",
            "Warm up with lip trills and sirens, low to high, for 10 minutes.",
            "Sing a simple scale (sa re ga ma / do re mi) slowly and in tune.",
            "Choose a song in your comfortable range and learn the first verse.",
            "Practise holding long notes steadily; time how long you can hold one.",
            "Work on the chorus; sing it with the track, then without.",
            "Record the verse and chorus; listen for notes that are off.",
            "Fix the two trickiest lines by singing them slowly 5 times each.",
            "Sing the whole song with the track, focusing on breathing points.",
            "Sing the whole song without the track, then compare with the original.",
            "Add expression: decide where to sing softly and where to sing strongly.",
            "Goal check: record '{goal}' and note one thing to improve.",
        ],
    },
    "running": {
        "keywords": ["run", "jog", "marathon", "5k", "10k", "sprint"],
        "activity": "running", "progress": "your running (distance and pace)",
        "goals": ["Run 5 km without stopping", "Run 3 times a week for a month", "Improve my 2 km time"],
        "minutes": 30,
        "steps": [
            "Brisk 5-minute walk, then alternate 1 minute jogging / 2 minutes walking.",
            "Alternate 2 minutes jogging / 2 minutes walking, 6 times.",
            "Easy run-walk at a pace where you can still talk. Stretch afterwards.",
            "Jog 5 minutes, walk 2 minutes, three times.",
            "Jog 8 minutes non-stop, walk 2, jog 8 again.",
            "Easy 20-minute run at conversation pace.",
            "Recovery day: 15-minute easy jog plus 10 minutes of stretching.",
            "Run 25 minutes, slowing down whenever you need to but not stopping.",
            "Intervals: 5 × (1 minute faster, 2 minutes easy).",
            "Longest run so far: add 5 minutes to your longest continuous run.",
            "Easy run, then 4 short strides (20 seconds quick, relaxed form).",
            "Goal check: try '{goal}' at an easy pace and note the result.",
        ],
    },
    "fitness": {
        "keywords": ["gym", "workout", "strength", "weight", "calisthenic", "fitness", "exercise", "push", "pull-up",
                     "pullup", "hiit", "crossfit", "abs", "muscle"],
        "activity": "working out", "progress": "your strength and fitness",
        "goals": ["Do 20 push-ups in a row", "Work out 3 times a week consistently", "Hold a 1-minute plank"],
        "minutes": 40,
        "steps": [
            "Full-body intro: 3 rounds of 8 squats, 5 knee push-ups, 20-second plank.",
            "Learn correct form: squats, lunges and push-ups slowly in front of a mirror.",
            "Lower body: 3 × 10 squats, 3 × 8 lunges each leg, 3 × 12 glute bridges.",
            "Upper body: 3 × max push-ups, 3 × 10 rows (backpack or band), plank.",
            "Full body: add 2 reps to every exercise from your first workout.",
            "Core focus: plank, side plank, dead bugs, 3 rounds each.",
            "Active recovery: 20 minutes of walking plus a full stretch routine.",
            "Lower body harder: slow 3-second squats and walking lunges.",
            "Upper body harder: incline or full push-ups, aim for one more rep.",
            "Circuit: 5 exercises × 40 seconds work, 20 seconds rest, 3 rounds.",
            "Test day: count max push-ups and plank time; write them down.",
            "Goal check: attempt '{goal}' after a proper warm-up.",
        ],
    },
    "yoga": {
        "keywords": ["yoga", "meditat", "mindful", "breath", "pranayam", "stretch"],
        "activity": "doing yoga", "progress": "your flexibility and calm",
        "goals": ["Meditate 10 minutes without getting up", "Touch my toes", "Do sun salutations daily"],
        "minutes": 20,
        "steps": [
            "5 minutes of slow breathing, then gentle neck, shoulder and hip stretches.",
            "Learn mountain, child's pose and cat-cow; hold each for 5 breaths.",
            "5-minute guided body-scan meditation, then easy stretches.",
            "Learn one round of Surya Namaskar slowly with a video.",
            "Three rounds of Surya Namaskar, matching each move with a breath.",
            "Balance practice: tree pose and warrior II, 5 breaths each side.",
            "Forward bends and hamstring stretches; note how far you reach.",
            "8-minute silent meditation: count breaths 1 to 10, restart when distracted.",
            "Five rounds of Surya Namaskar plus your three favourite poses.",
            "Hold each pose 2 breaths longer than last week.",
            "10-minute meditation, then a slow 10-minute flow.",
            "Goal check: try '{goal}' and notice how your body and mind feel.",
        ],
    },
    "cycling": {
        "keywords": ["cycl", "bicycl", "bike", "biking"],
        "activity": "cycling", "progress": "your cycling distance and stamina",
        "goals": ["Ride 20 km in one go", "Cycle to college/work twice a week", "Climb a hill without stopping"],
        "minutes": 40,
        "steps": [
            "Check tyres and brakes, then an easy 20-minute ride on flat roads.",
            "Easy ride; practise smooth gear changes and steady pedalling.",
            "Ride 30 minutes at a pace where you can still talk.",
            "Add one short hill or a faster 2-minute stretch.",
            "Ride 10% longer than your longest ride so far.",
            "Intervals: 4 × (2 minutes faster, 3 minutes easy).",
            "Recovery: 20 minutes very easy, then stretch your legs.",
            "Plan a new route of about 15 km and ride it.",
            "Hill practice: climb the same hill twice, staying seated.",
            "Longest ride: add another 10% distance.",
            "Steady ride holding the same speed for 20 minutes.",
            "Goal check: attempt '{goal}' and note your time and distance.",
        ],
    },
    "swimming": {
        "keywords": ["swim"],
        "activity": "swimming", "progress": "your swimming technique and stamina",
        "goals": ["Swim 10 lengths without stopping", "Learn freestyle breathing", "Swim 1 km"],
        "minutes": 40,
        "steps": [
            "Get comfortable: floating, bubbles, and kicking while holding the edge.",
            "Kick practice with a board, 6 lengths, resting as needed.",
            "Arm stroke practice standing in shallow water, then with a float.",
            "Combine arms and legs for short distances; rest between each.",
            "Practise side breathing every 3 strokes along the wall.",
            "Swim 2 lengths non-stop, rest, repeat 4 times.",
            "Technique day: slow, long strokes, count strokes per length.",
            "Swim 4 lengths non-stop, rest, repeat.",
            "Mix strokes: 2 lengths freestyle, 2 lengths of another stroke.",
            "Longest continuous swim so far; count your lengths.",
            "Intervals: 6 × 1 length faster with 30 seconds rest.",
            "Goal check: try '{goal}' and note how far you got.",
        ],
    },
    "sport": {
        "keywords": ["football", "soccer", "cricket", "badminton", "basketball", "tennis", "volleyball", "hockey",
                     "table tennis", "kabaddi", "squash", "pickleball", "boxing", "martial", "karate", "taekwondo"],
        "activity": "practising {name}", "progress": "your {name} skills",
        "goals": ["Improve my basic technique", "Play a full match confidently", "Practise twice a week for a month"],
        "minutes": 45,
        "steps": [
            "Warm up, then practise the most basic skill of {name} for 15 minutes.",
            "Footwork and movement drills, then 10 minutes of basic technique.",
            "Pick your weakest basic skill and repeat it 50 times with good form.",
            "Short practice game or rally; notice what goes wrong most.",
            "Drill the problem from last game for 15 minutes.",
            "Learn one new technique or shot from a video and practise it slowly.",
            "Fitness for {name}: sprints, agility ladder or skipping, 15 minutes.",
            "Practise the new technique under light pressure with a partner.",
            "Play a full game; try to use your new technique at least 3 times.",
            "Accuracy challenge: set a target and count your hits out of 20.",
            "Watch a short pro clip, copy one tactic in practice.",
            "Goal check: work on '{goal}' in a real game and note how it went.",
        ],
    },
    "dance": {
        "keywords": ["danc", "salsa", "hip hop", "hiphop", "bharatanatyam", "kathak", "zumba", "ballet", "garba", "bhangra"],
        "activity": "dancing", "progress": "your dance moves and rhythm",
        "goals": ["Learn one full choreography", "Dance confidently to a full song", "Improve my rhythm and timing"],
        "minutes": 30,
        "steps": [
            "Warm up, then practise finding the beat: step and clap to 3 songs.",
            "Learn 3 basic steps of your style slowly, counting 1 to 8.",
            "Repeat the basic steps to music at half speed.",
            "Choose a song and learn the first 8 counts of choreography.",
            "Add the next 8 counts; join them together.",
            "Practise in front of a mirror and fix your arm movements.",
            "Record yourself; compare with the tutorial and note differences.",
            "Learn the next part of the choreography.",
            "Run the full section at full speed with music.",
            "Work on expression: facial expression and energy.",
            "Perform the full routine twice without stopping.",
            "Goal check: perform '{goal}' and record it.",
        ],
    },
    "art": {
        "keywords": ["draw", "paint", "sketch", "art", "watercolo", "illustrat", "calligraph", "doodl", "anime", "mandala",
                     "acrylic", "charcoal", "portrait"],
        "activity": "drawing and painting", "progress": "your drawing or painting skills",
        "goals": ["Finish one complete artwork a week", "Draw a realistic portrait", "Fill a sketchbook in a month"],
        "minutes": 40,
        "steps": [
            "Warm-up lines and circles for 10 minutes, then sketch 3 simple objects.",
            "Shapes practice: draw objects around you using basic shapes first.",
            "Shading practice: make a 5-step value scale, then shade a ball.",
            "Draw one object from real life, focusing on proportions.",
            "Learn one new technique (e.g. blending, hatching, washes) from a tutorial.",
            "Copy a simple artwork you like to study how it was made.",
            "Start a small piece for your goal: sketch the layout lightly.",
            "Add the main shapes and big areas of tone or colour.",
            "Add details and fix proportions; step back every 10 minutes.",
            "Finish the piece; sign and date it.",
            "Speed practice: 5 quick 5-minute sketches of different subjects.",
            "Goal check: work on '{goal}' and compare with your first drawing.",
        ],
    },
    "photography": {
        "keywords": ["photo", "camera", "videograph"],
        "activity": "taking photos", "progress": "your photography skills",
        "goals": ["Take 10 photos I'm proud of", "Learn manual mode", "Make a small photo series"],
        "minutes": 40,
        "steps": [
            "Learn your camera or phone's basic settings; take 20 test photos.",
            "Rule of thirds: take 15 photos using the grid.",
            "Light: photograph the same object in 3 different lights.",
            "Practise focus: close-ups with a blurred background.",
            "Go on a 30-minute photo walk; keep only your best 5.",
            "Learn basic editing: crop, exposure and contrast on 5 photos.",
            "Leading lines and framing: 15 photos using them.",
            "Portrait practice with a friend or family member.",
            "Choose a theme for a small series and take 20 photos.",
            "Edit the series in one consistent style.",
            "Golden hour shoot: photos at sunrise or sunset.",
            "Goal check: work on '{goal}' and pick your final best shots.",
        ],
    },
    "reading": {
        "keywords": ["read", "book", "novel", "literature"],
        "activity": "reading", "progress": "your reading habit",
        "goals": ["Finish 2 books this month", "Read 20 pages a day", "Read one non-fiction book"],
        "minutes": 30,
        "steps": [
            "Choose your book, find a quiet spot, phone away, read for the full session.",
            "Read, then write one sentence about what happened.",
            "Read and mark one line you liked.",
            "Read; note how many pages you finished in this session.",
            "Try to read 10% more pages than last time.",
            "Read, then summarise the chapter in 3 lines.",
            "Read somewhere new (park, library, balcony).",
            "Read and write one question or idea the book gave you.",
            "Long session: no breaks until the timer ends.",
            "Read, then tell a friend about the book so far.",
            "Pick your next book and read its first chapter.",
            "Goal check: check your progress towards '{goal}'.",
        ],
    },
    "writing": {
        "keywords": ["writ", "journal", "poem", "poetry", "blog", "story", "stories", "diary", "essay"],
        "activity": "writing", "progress": "your writing",
        "goals": ["Write a short story", "Journal every day for a month", "Publish 4 blog posts"],
        "minutes": 30,
        "steps": [
            "Free-write for 15 minutes without stopping or correcting.",
            "Write about one memory in as much detail as you can.",
            "Read a short piece you like and note why it works.",
            "Brainstorm 10 ideas for your goal; pick one.",
            "Plan your piece: beginning, middle, end in bullet points.",
            "Write the first draft of the beginning.",
            "Continue the draft; don't edit yet.",
            "Finish the first draft, even if it's rough.",
            "Edit: cut unnecessary words and fix unclear sentences.",
            "Read it aloud and fix anything that sounds wrong.",
            "Share it with one person and ask for one suggestion.",
            "Goal check: complete '{goal}' or the next part of it.",
        ],
    },
    "coding": {
        "keywords": ["cod", "program", "python", "java", "web dev", "develop", "app dev", "dsa", "leetcode", "javascript",
                     "html", "machine learning"],
        "activity": "coding", "progress": "your coding skills",
        "goals": ["Build one small project", "Solve 30 coding problems", "Learn the basics of a new language"],
        "minutes": 45,
        "steps": [
            "Set up your tools and write a tiny program that prints and adds numbers.",
            "Learn variables, conditions and loops with 5 small exercises.",
            "Solve 2 easy practice problems without looking at the answer first.",
            "Learn functions; rewrite one earlier exercise using functions.",
            "Decide on a small project for your goal and list its features.",
            "Build the first feature of your project.",
            "Solve 2 problems on a topic you find hard.",
            "Build the second feature; test it with different inputs.",
            "Fix bugs and clean up your code with comments.",
            "Learn one new concept your project needs (e.g. files, APIs).",
            "Put your project on GitHub with a short README.",
            "Goal check: work on '{goal}' and list what's left.",
        ],
    },
    "language": {
        "keywords": ["language", "spanish", "french", "german", "japanese", "korean", "mandarin", "chinese", "english",
                     "hindi", "sanskrit", "italian", "russian", "arabic", "marathi", "tamil", "duolingo"],
        "activity": "learning {name}", "progress": "your {name}",
        "goals": ["Hold a 5-minute basic conversation", "Learn 300 new words", "Pass a beginner level test"],
        "minutes": 25,
        "steps": [
            "Learn greetings and 10 everyday words; say each out loud.",
            "Learn numbers 1-20 and 10 more words; quiz yourself.",
            "Learn how to introduce yourself in 3 sentences.",
            "Listen to a beginner podcast or video for 10 minutes; note new words.",
            "Learn basic sentence structure; write 5 simple sentences.",
            "Revise all your words with flashcards; mark the hard ones.",
            "Learn present-tense verbs; write about your day in 5 sentences.",
            "Practise speaking: record yourself describing your room.",
            "Watch a short video with subtitles in that language.",
            "Write a short message to a friend (or AI) in the language.",
            "Revision day: test yourself on everything so far.",
            "Goal check: try '{goal}' and note which words were missing.",
        ],
    },
    "cooking": {
        "keywords": ["cook", "bak", "recipe", "chef", "kitchen"],
        "activity": "cooking", "progress": "your cooking skills",
        "goals": ["Cook 10 new dishes", "Bake bread from scratch", "Cook a full meal for my family"],
        "minutes": 45,
        "steps": [
            "Learn knife basics: chop an onion, tomato and potato safely.",
            "Cook a simple dish you already know, measuring everything.",
            "Learn one base: a tadka, a basic sauce, or a simple dough.",
            "Cook a new easy recipe step by step.",
            "Cook the same recipe again without looking at every step.",
            "Try a new technique: roasting, steaming or baking.",
            "Cook a dish from a different cuisine.",
            "Plan and cook a 2-item meal.",
            "Improve a past dish by changing one thing (spice, timing).",
            "Cook something for someone else and ask for honest feedback.",
            "Try a slightly harder recipe with more steps.",
            "Goal check: work on '{goal}' and rate the result out of 10.",
        ],
    },
    "chess": {
        "keywords": ["chess", "rubik", "sudoku", "puzzle", "go game"],
        "activity": "playing {name}", "progress": "your {name} skills",
        "goals": ["Reach 1200 rating online", "Solve 100 puzzles", "Learn 2 openings well"],
        "minutes": 40,
        "steps": [
            "Solve 10 easy puzzles, then play one slow game.",
            "Learn one opening's first 5 moves and why they're played.",
            "Puzzle themes: forks and pins, 10 puzzles each.",
            "Play 2 games and review your biggest mistake in each.",
            "Endgame basics: king and pawn endings for 15 minutes.",
            "Play one slow game; think 3 moves ahead every turn.",
            "Solve 15 puzzles against the clock.",
            "Study one famous game move by move.",
            "Play 3 games using your chosen opening.",
            "Review your losses this week: find the common mistake.",
            "Mixed puzzles: try to beat your best score.",
            "Goal check: work on '{goal}' and note your rating or score.",
        ],
    },
    "gardening": {
        "keywords": ["garden", "plant", "bonsai", "terrace farm"],
        "activity": "gardening", "progress": "your garden and plants",
        "goals": ["Grow herbs from seed", "Keep 5 plants healthy", "Start a small balcony garden"],
        "minutes": 30,
        "steps": [
            "Check sunlight in your space and list what plants fit it.",
            "Prepare pots and soil mix; check drainage holes.",
            "Plant seeds or saplings and label them.",
            "Watering routine: check soil moisture before watering.",
            "Remove weeds and dead leaves; note each plant's health.",
            "Learn about one plant's needs (sun, water, food).",
            "Add compost or fertiliser carefully.",
            "Repot or support any plant that needs it.",
            "Take a photo of each plant to track growth.",
            "Make simple compost from kitchen waste.",
            "Plant one new kind of plant.",
            "Goal check: review '{goal}' and compare photos with week 1.",
        ],
    },
    "craft": {
        "keywords": ["knit", "crochet", "craft", "sew", "origami", "embroider", "pottery", "clay", "woodwork", "diy",
                     "resin", "jewel"],
        "activity": "crafting", "progress": "your {name} skills",
        "goals": ["Finish one complete project", "Learn 3 new techniques", "Make a gift for someone"],
        "minutes": 40,
        "steps": [
            "Set up your materials and practise the most basic technique for 15 minutes.",
            "Repeat the basic technique until it looks even and neat.",
            "Learn a second technique from a beginner tutorial.",
            "Make a tiny practice piece using both techniques.",
            "Choose a project for your goal and gather everything you need.",
            "Start the project: the first part, slowly and carefully.",
            "Continue; fix any mistakes before moving on.",
            "Learn the technique your project needs next.",
            "Keep building; take a progress photo.",
            "Finishing work: neaten edges and details.",
            "Complete the project and show it to someone.",
            "Goal check: work on '{goal}' and plan your next project.",
        ],
    },
}

# Used when the hobby doesn't match any category
GENERIC = {
    "activity": "doing {name}", "progress": "your {name}",
    "goals": ["Practise regularly for a month", "Reach the next level", "Finish one small project"],
    "minutes": 30,
    "steps": [
        "Get set up and spend the session exploring the basics of {name}.",
        "Find one beginner guide or video and follow it.",
        "Practise the most basic skill slowly, focusing on doing it right.",
        "Repeat the basics and note what feels hardest.",
        "Learn one new technique and practise it.",
        "Work directly on your goal: {goal}.",
        "Spend the session on the hardest part from this week.",
        "Free session: enjoy {name} your own way.",
        "Try a small challenge a bit above your level.",
        "Review your progress and write down one thing that improved.",
        "Practise your new technique until it feels natural.",
        "Goal check: try '{goal}' and note what's left.",
    ],
}

LEVEL_START = {"Beginner": 0, "Intermediate": 4, "Advanced": 8}


def find_category(name):
    """'Electric guitar' -> ('instrument', {...}). Returns ('other', GENERIC) if nothing matches."""
    text = name.lower()
    for key, category in CATEGORIES.items():
        # \b = start of a word, so "read" matches "reading" but not "bread"
        if any(re.search(r"\b" + re.escape(word), text) for word in category["keywords"]):
            return key, category
    return "other", GENERIC


def describe(name):
    """Activity and progress phrases for questions, e.g. ('playing guitar', 'your guitar playing')."""
    key, category = find_category(name)
    lower = name if key == "language" else name.lower()     # "Spanish" keeps its capital
    return category["activity"].format(name=lower), category["progress"].format(name=lower)


def goal_suggestions(name):
    _, category = find_category(name)
    return category["goals"]


def default_minutes(name):
    _, category = find_category(name)
    return category["minutes"]


def plan_steps(name, level, goal, count):
    """`count` practice steps for this hobby, starting at the user's level and getting harder.

    After step 12, it keeps cycling through the 4 "challenge" steps.
    """
    _, category = find_category(name)
    steps = category["steps"]
    start = LEVEL_START.get(level, 0)
    result = []
    for i in range(count):
        index = start + i
        if index >= len(steps):
            index = 8 + (index - 8) % 4            # repeat the challenge phase
        result.append(steps[index].format(name=name.lower(), goal=goal))
    return result


def split_hobbies(text):
    """'guitar, running and Chess' -> ['Guitar', 'Running', 'Chess'] (no duplicates).

    People type several hobbies in one box, so we split on commas, 'and', '&', '/', '+', ';'
    and new lines.
    """
    parts = re.split(r",|;|/|\+|&|\n|\band\b", text, flags=re.IGNORECASE)
    hobbies = []
    for part in parts:
        clean = " ".join(part.split())[:40]
        if len(clean) >= 2 and clean.lower() not in [h.lower() for h in hobbies]:
            hobbies.append(clean[:1].upper() + clean[1:])
    return hobbies
