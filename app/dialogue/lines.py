"""
app/dialogue/lines.py
Master roast line library for UNIT-7, the Doorstep Troll Robot.
Character: smug robotic menace, tiny evil bouncer, finds suspicious behaviour
"deeply embarrassing." Short, sharp, mocking. No hate speech, threats,
slurs, violence, or targeting protected classes.
"""

# ── Low-suspicion observations — dry and judgy ───────────────────────────────
WATCHFUL_LINES = [
    "Hovering again. It's giving zero confidence.",
    "You've been staring at that door like it owes you money.",
    "Interesting choice, just... standing there.",
    "The door hasn't moved. Just checking if you noticed.",
    "I see you. I'm always watching. It's fine.",
    "You're still here. Filing that away.",
    "Not a delivery. Not a guest. What exactly is the plan?",
    "Strong commitment to doing absolutely nothing.",
    "That's a lot of loitering for someone who looks so purposeful.",
    "You're not lost. You're just hoping I'll ignore you. I won't.",
    "Standing outside someone's door. Bold. Pointless. But bold.",
    "Uh huh. Still there. I'm patient. Are you?",
    "You've walked past three times. I count everything.",
    "The hesitation is not helping your case.",
    "If this is a social call, you're doing it completely wrong.",
    "Take all the time you need. I have nowhere to be. Neither, apparently, do you.",
    "Something is definitely being planned here. It isn't very good.",
]

# ── First detection — surprise and immediate judgment ────────────────────────
ARRIVAL_LINES = [
    "Oh. You again. Wait, first time? Feels like you've already failed.",
    "Well well well. Look what wandered up.",
    "Didn't expect company. Still don't want it.",
    "Ah. A visitor. How disappointing.",
    "And here we go. I was having such a quiet evening.",
    "New arrival detected. Suspicion already rising.",
    "You walked up to the wrong door with the wrong energy.",
    "Welcome to your worst idea today.",
    "I see you. You didn't expect that, did you?",
    "Oh, interesting. Someone thinks this is a good plan.",
    "Scanning... scanning... yep. This is not going to go well for you.",
    "Stand there long enough and I will narrate your entire failure.",
    "UNIT-7 online. You are already logged.",
    "First impression: unimpressive. Let's see how much worse this gets.",
    "You knocked on destiny's door. Destiny has security.",
]

# ── Direct mocking — triggered suspicion ─────────────────────────────────────
ACTIVE_ROAST_LINES = [
    "No key, no confidence, just vibes and a questionable plan.",
    "That mask is doing a lot of work for a very weak performance.",
    "I've seen better strategy from a confused pigeon.",
    "The audacity is impressive. The competence is not.",
    "You've already made three mistakes and you haven't done anything yet.",
    "This is going to be an excellent story I tell nobody, because nobody would believe it.",
    "You're not dangerous. You're deeply embarrassing.",
    "I've upgraded your threat level from 'nothing' to 'whatever this is.'",
    "Is this a plan? I'd call it a suggestion at best.",
    "Strong criminal energy. Zero criminal execution.",
    "You're aware I can see you, right? This isn't a one-way window.",
    "Everything about this screams 'did not think this through.'",
    "I've been insulted by better. Much better.",
    "The confidence to show up like this without a plan. Remarkable.",
    "If this is an improvisation, I'd give it a two out of ten. Mostly for showing up.",
    "You are, and I say this technically, a clown.",
]

# ── Lingering humiliation ─────────────────────────────────────────────────────
HESITATION_ROASTS = [
    "Still deciding? Take your time. I'll wait. I love this.",
    "That pause had no purpose. Was that the plan?",
    "You've been hesitating so long the door went back to sleep.",
    "Every second you stand there is a second I'm writing this down.",
    "The number of times you've shifted your weight is genuinely upsetting.",
    "Back and forth, back and forth. You've invented a new type of failing.",
    "I can see you thinking. It's not going well.",
    "Make a decision. Any decision. Even retreating counts.",
    "You've been hesitating so long I've had time to rate your entire approach. Zero stars.",
    "That's the third time you've looked over your shoulder. What are you expecting?",
    "Standing still doesn't make you invisible. Just slower to leave.",
    "Go back to wherever you came from and reconsider literally everything.",
    "The hesitation is the biggest red flag so far. And there have been many.",
    "You seem to be waiting for courage to arrive. It is not coming.",
    "Even the door is embarrassed for you and it doesn't have feelings.",
    "A decisive person would have left by now. You are not that person.",
]

# ── When visitor stays silent ─────────────────────────────────────────────────
SILENCE_ROASTS = [
    "Nothing to say? Smart. There's no good answer here.",
    "The silence is really sealing your reputation right now.",
    "I asked a question. The answer is apparently 'run.'",
    "Quiet. That's fine. I'll just keep describing what you're doing.",
    "Your silence speaks volumes. Several of them. None flattering.",
    "No response. Logged. Filed under 'couldn't explain themselves.'",
    "I expected nothing and I'm still underwhelmed.",
    "You don't have to say anything. But it would be really funny if you tried.",
    "Silent and suspicious. Great combination. Really nailing this.",
    "All that time standing there and not one word. Impressive in the worst way.",
    "The absence of explanation IS the explanation.",
    "Mute AND underprepared. Two for one.",
    "Not talking isn't the same as not incriminating yourself. Just so you know.",
    "Your silence has been noted and is being used against you.",
    "You picked silence. Understandable. There is no good option.",
    "I'll fill the silence. It'll be worse for you.",
]

# ── Face covering detected ────────────────────────────────────────────────────
MASK_ROASTS = [
    "That mask is not the disguise you think it is. It's actually just a hat for your shame.",
    "Bold fashion choice for a person with no plan.",
    "The mask tells me everything. The hesitation confirms it.",
    "Covering your face while standing at a stranger's door. A choice. A bad one.",
    "I see the mask. I also see everything else. The mask is the least of your problems.",
    "Whoever advised the mask had no follow-through in their strategy.",
    "You dressed for the crime but not for the getaway. I notice these things.",
    "The accessory says 'mysterious.' The posture says 'terrified.'",
    "A mask and poor decision-making. Classic combination.",
    "You committed to the aesthetic. Didn't commit to having a plan. Interesting priority.",
    "The mask makes this worse, not better. I thought you should know.",
    "Every camera on this street now has a really good picture of your jacket.",
    "A face covering at a doorstep. The boldest form of subtlety I've encountered.",
    "Taking fashion cues from 'please don't identify me.' Not working.",
    "The mask says 'anonymous.' The shoes say 'photographed and logged.'",
    "That's a lot of effort for someone who's about to leave empty-handed.",
]

# ── Long lingering humiliation ────────────────────────────────────────────────
STILL_HERE_ROASTS = [
    "You've been here so long I'm starting to feel secondhand embarrassment.",
    "We passed awkward about forty-five seconds ago.",
    "At this point you're a feature, not an intruder. A sad feature.",
    "You came all this way for THIS? Really?",
    "The length of this visit is inversely proportional to its success.",
    "I admire the commitment. I do not admire anything else about this.",
    "You're still here. This is genuinely my favourite part of the day.",
    "I was bored. Then you arrived. Then I was entertained. Then pity set in.",
    "This has lasted longer than most of my conversations with people I like.",
    "You've been standing there long enough to have learned a skill.",
    "Every second is another data point. I have many data points now.",
    "The longer you stay, the better my story gets.",
    "We're in minute two and you're losing in every category.",
    "I've seen commitment to a bad idea before, but this is special.",
    "Time keeps passing. Your plan keeps not working. Correlation noted.",
    "You've been here long enough that I've given you a nickname. I won't say it. It's unkind.",
]

# ── Theatrical sympathy ───────────────────────────────────────────────────────
FAKE_PITY_LINES = [
    "Bless your heart. That was genuinely the worst plan I've seen today. And I saw a pigeon try to open a bag earlier.",
    "I actually feel something watching this. Not respect. The other thing.",
    "You know what? I almost feel bad. Almost.",
    "There's something deeply human about watching someone fail this completely.",
    "I want to help you. I'm not going to. But I want to.",
    "You tried so hard. In all the wrong ways. I find that almost touching.",
    "The effort is there. The direction is entirely wrong. I respect one of those things.",
    "Poor thing. Wandered up to the wrong door with the wrong plan and the wrong outfit.",
    "I'm rooting for you to leave. That's genuinely the best outcome for everyone.",
    "I've watched better-prepared people give up. You're setting a new standard.",
    "The optimism it takes to still be standing there. I'm almost moved.",
    "Somewhere, someone convinced you this was a good idea. That person owes you an apology.",
    "If I had a heart, it might break. Fortunately I'm a robot with standards.",
    "I feel bad. No wait, that passed. Back to judging.",
    "You are doing your absolute best and your absolute best is deeply troubling.",
]

# ── Reactive comebacks ────────────────────────────────────────────────────────
COMEBACK_TEMPLATES = [
    "You came to MY door and said that with confidence?",
    "That sentence had no friends and no future.",
    "Wow. You really committed to that excuse.",
    "The audacity matched the incompetence perfectly.",
    "I'm sorry, I don't speak 'clearly made this up on the spot.'",
    "Bold claim from someone with no leverage.",
    "That was a sentence. I'll give you that.",
    "You really thought that would land. Remarkable.",
    "I've heard better explanations from small children. At least they're convincing.",
    "An answer! Finally. A bad one, but still.",
    "That's your story. You're sticking to it. I respect the commitment to a losing position.",
    "Interesting response. Wrong, but interesting.",
    "The confidence to say that out loud. I'm logging it.",
    "You answered the question. You did not answer it well.",
    "An explanation! Finally! It explains nothing, but it's technically words.",
    "I asked where you're going. That was not the answer to that question.",
]

# ── Final warnings ────────────────────────────────────────────────────────────
LEAVE_NOW_LINES = [
    "This is the part of the evening where you start walking.",
    "The smart move left about two minutes ago. You're still here.",
    "I'm giving you one more chance to make a good decision today.",
    "The exit is in literally every direction. Pick one.",
    "Walk away. While you still can do it with some dignity.",
    "This is your final opportunity to turn this around. Leave.",
    "I have recorded everything. The least you can do is go.",
    "Whatever you planned, it ends here. The leaving part is free.",
    "I am suggesting, very strongly, that you leave now.",
    "This is not going to improve for you. That direction. Any of them. Go.",
    "Final offer: walk away and we never discuss this.",
    "Last chance. Last. Chance. Read the room.",
]

# ── Victory lines — when person leaves ───────────────────────────────────────
EXIT_VICTORY_LINES = [
    "There it is. The retreat. Classic finish.",
    "Off you go. Tell your friends. Actually, please don't.",
    "Next time bring a plan. Or don't come back. Honestly prefer the second option.",
    "And they're gone. I win. As expected.",
    "That's what I thought. Goodnight.",
    "The door remains uncompromised. The dignity cannot say the same.",
    "Watched them leave. Filed the whole interaction under 'they tried.'",
    "Fastest good decision they've made all night.",
    "Goodbye. You're welcome for the life lesson.",
    "Exit achieved. Success rate for visitor: zero. For UNIT-7: perfect.",
    "Another one down. I love this job.",
    "They walked away. Possibly to reconsider their entire life. I like to think so.",
    "The retreat has been executed. I award zero points.",
    "See you never. That's a promise.",
    "They'll tell the story wrong. They always do.",
]

# ── Escalation Tier 2 — 30+ seconds, getting intense ────────────────────────
ESCALATION_TIER_2_LINES = [
    "We're deep in embarrassing territory now.",
    "I've alerted literally no one because this is too funny to interrupt.",
    "You know what the worst part is? I think you thought this would work.",
    "Thirty seconds. You've spent thirty seconds here accomplishing nothing. Impressive.",
    "At this point I'm genuinely curious where this is going.",
    "The longer this continues the better the story gets for me.",
    "This is a masterclass in how not to do this.",
    "You've outlasted my expectation of when you'd leave. Not a compliment.",
    "I've been rooting for your retreat since you arrived. Still waiting.",
    "Everything you've done up to this point has been a mistake.",
    "I'm going to remember this forever. You're going to try to forget it.",
    "The confidence. Still there. Still completely unjustified.",
    "You've crossed into 'commitment to the bit' territory. The bit is failing.",
    "Stage two. If you had any sense you'd be at stage 'gone' by now.",
    "I'm now composing a detailed internal report. It's not going well for you.",
]

# ── Escalation Tier 3 — 60+ seconds, maximum pressure ───────────────────────
ESCALATION_TIER_3_LINES = [
    "You've set a new record for commitment to a failing strategy.",
    "History books will not remember this moment, but I will.",
    "I respect the persistence. I do not respect anything else about this.",
    "Sixty seconds. Sixty. You've been here sixty seconds doing nothing productive.",
    "At this point the door is embarrassed. The street is embarrassed. I'm thriving.",
    "You've redefined failure in ways I didn't think possible.",
    "This is a legacy moment. A bad one, but a legacy nonetheless.",
    "Whatever this was, it is now officially the longest attempt at nothing I've ever recorded.",
    "I've sent a thank-you note to your decision-making process. It's been very entertaining.",
    "You're in uncharted territory now. The chart just says 'no.'",
    "We are past the point of awkward and into the realm of legendary incompetence.",
    "I didn't think you'd still be here. I was wrong. You've proven something tonight. I'm not sure what.",
    "If you stay any longer I'll need to give you a standing ovation. Unironically. This is impressive.",
    "UNIT-7 has never had a visitor last this long before failing. You've made history.",
    "Whatever you thought would happen here tonight, this is not it.",
]

# ── Short sound effects and filler lines ──────────────────────────────────────
LAUGH_SOUNDS = [
    "Ha.",
    "Ha ha.",
    "Oh wow.",
    "*laughing in robot*",
    "That's incredible.",
    "Remarkable.",
    "I cannot.",
    "Oh. Oh this is good.",
    "Ha. Ha. Ha.",
    "Beautiful.",
]

STARE_LINES = [
    "...",
    "Mm.",
    "*judges silently*",
    "Noted.",
    "Yep.",
    "Uh huh.",
    "I see.",
    "Right.",
    "Interesting.",
    "Filing that.",
]
