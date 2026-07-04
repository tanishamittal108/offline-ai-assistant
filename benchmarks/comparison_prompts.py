"""
benchmarks/comparison_prompts.py
===================================
PHASE 4: Standardized prompt set for the model comparison study.

40 prompts total, 8 per category, covering:
    - reasoning
    - coding
    - summarization
    - structured JSON generation
    - general knowledge

Kept in its own module so the prompt set is easy to audit, extend, or
swap out without touching the benchmark runner logic. Increase/decrease
COMPARISON_PROMPTS freely -- model_comparison.py adapts automatically.
"""

COMPARISON_PROMPTS = [
    # ---------------- Reasoning (8) ----------------
    {"id": "r01", "category": "reasoning",
     "prompt": "If a train travels 60 miles in 1.5 hours, what is its average speed? Show your reasoning."},
    {"id": "r02", "category": "reasoning",
     "prompt": "A farmer has 17 sheep, all but 9 die. How many are left? Explain your reasoning."},
    {"id": "r03", "category": "reasoning",
     "prompt": "Why does ice float on water? Explain the underlying physical reason."},
    {"id": "r04", "category": "reasoning",
     "prompt": "If all roses are flowers and some flowers fade quickly, can we conclude some roses fade quickly? Explain."},
    {"id": "r05", "category": "reasoning",
     "prompt": "Explain why a slightly used car often costs much less than a new one despite being almost identical."},
    {"id": "r06", "category": "reasoning",
     "prompt": "You have a 3-liter and a 5-liter jug. How can you measure exactly 4 liters? Explain step by step."},
    {"id": "r07", "category": "reasoning",
     "prompt": "Why might two countries with similar GDP have very different standards of living? Give reasoning."},
    {"id": "r08", "category": "reasoning",
     "prompt": "Explain the difference between correlation and causation with a simple example."},

    # ---------------- Coding (8) ----------------
    {"id": "c01", "category": "coding",
     "prompt": "Write a Python function to check if a number is prime."},
    {"id": "c02", "category": "coding",
     "prompt": "Write a Python function that reverses a singly linked list."},
    {"id": "c03", "category": "coding",
     "prompt": "Write a Python function to find the longest common prefix among a list of strings."},
    {"id": "c04", "category": "coding",
     "prompt": "Write a Python function implementing binary search on a sorted list."},
    {"id": "c05", "category": "coding",
     "prompt": "Write a Python function that detects whether a string has balanced parentheses."},
    {"id": "c06", "category": "coding",
     "prompt": "Write a Python function to merge two sorted lists into one sorted list."},
    {"id": "c07", "category": "coding",
     "prompt": "Write a Python decorator that times how long a function takes to run."},
    {"id": "c08", "category": "coding",
     "prompt": "Write a Python function to compute the Fibonacci sequence up to n terms, using memoization."},

    # ---------------- Summarization (8) ----------------
    {"id": "s01", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Cloud computing allows organizations to rent computing "
               "resources over the internet instead of owning physical hardware, offering scalability, "
               "reduced upfront cost, and flexible billing based on usage."},
    {"id": "s02", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Climate change refers to long-term shifts in temperature and "
               "weather patterns, primarily driven by human activities such as burning fossil fuels, "
               "which increases greenhouse gas concentrations in the atmosphere."},
    {"id": "s03", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Microservices architecture structures an application as a "
               "collection of small, independently deployable services that communicate over well-defined "
               "APIs, improving scalability and team autonomy at the cost of added operational complexity."},
    {"id": "s04", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Vaccines work by training the immune system to recognize and "
               "fight specific pathogens, typically by introducing a harmless component of the pathogen "
               "that triggers an immune response without causing disease."},
    {"id": "s05", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Supply chain disruptions occur when the flow of goods is "
               "interrupted by events like natural disasters, geopolitical conflict, or pandemics, "
               "leading to shortages, delays, and price increases across affected industries."},
    {"id": "s06", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Encryption transforms readable data into an unreadable format "
               "using mathematical algorithms and keys, ensuring that only authorized parties with the "
               "correct decryption key can access the original information."},
    {"id": "s07", "category": "summarization",
     "prompt": "Summarize in 2 sentences: Renewable energy sources like solar and wind generate power "
               "without depleting finite resources or emitting significant greenhouse gases, though they "
               "face challenges around intermittency and energy storage."},
    {"id": "s08", "category": "summarization",
     "prompt": "Summarize in 2 sentences: A startup's product-market fit describes the degree to which a "
               "product satisfies strong market demand, and is often considered the most important "
               "milestone before a company invests heavily in scaling its growth."},

    # ---------------- Structured JSON generation (8) ----------------
    {"id": "j01", "category": "json",
     "task": "Summarize this and provide confidence: 'Edge computing processes data closer to where "
             "it is generated rather than in a centralized cloud, reducing latency.'"},
    {"id": "j02", "category": "json",
     "task": "Summarize this and provide confidence: 'Quantum computing uses qubits, which can exist "
             "in superposition, to perform certain computations exponentially faster than classical computers.'"},
    {"id": "j03", "category": "json",
     "task": "Analyze the sentiment of this review: 'The food arrived cold and the waiter was rude, "
             "I will not be coming back.'"},
    {"id": "j04", "category": "json",
     "task": "Analyze the sentiment of this review: 'Absolutely loved the ambience and the staff were "
             "incredibly attentive throughout the evening.'"},
    {"id": "j05", "category": "json",
     "task": "Summarize this and provide confidence: 'Containerization packages an application with "
             "its dependencies into a single unit that runs consistently across environments.'"},
    {"id": "j06", "category": "json",
     "task": "Summarize this and provide confidence: 'A/B testing compares two versions of a product "
             "feature by randomly showing each version to different user segments and measuring outcomes.'"},
    {"id": "j07", "category": "json",
     "task": "Analyze the sentiment of this review: 'It works fine, does what it says, nothing special "
             "but nothing wrong with it either.'"},
    {"id": "j08", "category": "json",
     "task": "Summarize this and provide confidence: 'Zero-trust security assumes no user or device is "
             "automatically trusted, requiring continuous verification regardless of network location.'"},

    # ---------------- General knowledge (8) ----------------
    {"id": "k01", "category": "knowledge", "prompt": "What is the capital of Japan?"},
    {"id": "k02", "category": "knowledge", "prompt": "Who wrote the play 'Romeo and Juliet'?"},
    {"id": "k03", "category": "knowledge", "prompt": "What is the chemical symbol for gold?"},
    {"id": "k04", "category": "knowledge", "prompt": "How many continents are there on Earth?"},
    {"id": "k05", "category": "knowledge", "prompt": "What is the largest planet in our solar system?"},
    {"id": "k06", "category": "knowledge", "prompt": "In what year did World War II end?"},
    {"id": "k07", "category": "knowledge", "prompt": "What is the boiling point of water at sea level, in Celsius?"},
    {"id": "k08", "category": "knowledge", "prompt": "What programming paradigm does Python primarily support, alongside others?"},
]

assert len(COMPARISON_PROMPTS) == 40, "Expected exactly 40 standardized prompts (8 per category x 5 categories)"
