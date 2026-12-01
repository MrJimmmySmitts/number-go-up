"""The built-in catalogue of life tasks and the rules for picking from it."""

from __future__ import annotations

import re
from dataclasses import dataclass

from numbergoup.domain import Category, Rarity, Skill, _CATEGORY_KEYWORDS


@dataclass(frozen=True)
class CatalogueItem:
    """One built-in task."""

    title: str
    category: Category
    rarity: Rarity
    skills: tuple[Skill, ...]
    starter: bool


_RARITY_CODES = {
    "c": Rarity.COMMON,
    "u": Rarity.UNCOMMON,
    "r": Rarity.RARE,
    "e": Rarity.EPIC,
    "l": Rarity.LEGENDARY,
}
_SKILL_CODES = {skill.short: skill for skill in Skill}


def parse_catalogue(text: str) -> tuple[CatalogueItem, ...]:
    """Read the built-in catalogue.

    The format is a ``[category]`` heading followed by one task per line:
    a rarity letter (c, u, r, e, l), the skill tags, then the title. A leading
    ``*`` marks a task that starts in My tasks on a brand-new database.
    """
    items: list[CatalogueItem] = []
    category = Category.OTHER
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("["):
            category = Category(line.strip("[]"))
            continue
        starter = line.startswith("*")
        code, *rest = line.lstrip("*").split(" ")
        skills: list[Skill] = []
        while rest and rest[0] in _SKILL_CODES:
            skills.append(_SKILL_CODES[rest.pop(0)])
        items.append(
            CatalogueItem(" ".join(rest), category, _RARITY_CODES[code], tuple(skills), starter)
        )
    return tuple(items)


_CATALOGUE_TEXT = """
[self_care]
*c CON Drink two litres of water
c CON Take your vitamins
c CON WIS Take a long shower or bath
c CON Brush and floss before bed
c CON Moisturise and wear sunscreen
*c CON In bed before midnight
c CON Wake up at your planned time
c CON WIS No screens for the last hour before bed
c CON Eat a proper breakfast
*c CON Eat fruit and veg with every meal
c CON Skip the sugary drinks today
c CON Caffeine-free afternoon
c CON WIS Take a 20-minute power nap
c WIS CON Sit in the sun for 15 minutes
*c DEX Make the bed
c CON WIS Get dressed properly, even working from home
c CON Drink a glass of water first thing
c CON Eat dinner at the table, not the couch
c CON Take your medication on time
c CON WIS Open the windows and let fresh air in
c CON Have a healthy snack instead of junk
c CON WIS Listen to calming music to wind down
c CON Do a skincare routine
c CON Put the phone in another room overnight
u CON Get a haircut
u CON DEX Full grooming session
u WIS CON Take a proper lunch break away from the desk
u WIS Say no to something that would overload you
u CON Alcohol-free day
u CON CHA Get a massage
u CON WIS Have a lazy morning with no alarm
u CON Eat three vegetables you rarely eat
u CON Drink no coffee today
u CON WIS Take a full day off without work
u CON Get eight hours of sleep
u CON WIS Do something purely for fun
u CON Cook a nourishing meal for yourself
u CON WIS Have a long bath with a book
r CON Go to the dentist
r CON Full health check-up with your GP
r CON WIS Complete screen-free evening
r CON Replace worn-out shoes or pillows
r WIS CON Take a mental health day and actually rest
r CON STR Sauna or hot springs session
r CON Get your eyes tested
r CON WIS Sort out a health issue you've been putting off
r CON Skin check
e CON WIS Eight-hour sleeps every night for a week
e CON Alcohol-free month
e CON WIS Spa or wellness day out
e CON WIS Keep a sleep routine for a fortnight
e CON Cut sugar for a month
l CON WIS Keep the sleep routine for a whole month
l CON Break a bad habit for good (90 days clean)
l CON WIS Book and take a proper week-long holiday

[fitness]
*c STR 10-minute walk
c STR 20 push-ups
c STR 50 squats
c STR CON Plank for two minutes total
c STR Take the stairs instead of the lift
c STR CON 10,000 steps
c STR CON Morning mobility routine
c STR Stand up and move every hour
c STR CON 15 minutes of yoga
*c STR CON Stretch for 10 minutes
c STR 30 sit-ups or crunches
c STR CON Walk to the shops instead of driving
c STR Dance around the house for a song or three
c STR CON 5-minute cold shower finish
c STR 100 skips with a rope
*u STR 30 minutes of exercise
u STR CON Go for a jog
u STR Bodyweight circuit workout
u STR Gym session
u STR CON Bike ride
u STR CON Swim laps
u STR CON Hill or stair repeats
u STR DEX Play a sport for an hour
u STR CON Hour-long walk
u STR CON Foam roll and stretch after a workout
u STR CHA Group fitness class
u STR DEX Kick a ball or shoot hoops for half an hour
u STR CON Pilates session
u STR Kettlebell workout
u STR CON 15,000 steps
u STR DEX Martial arts or boxing session
r STR CON Run 5 km or an hour-long workout
r STR New personal best on a lift
r STR CON Ride 30 km
r STR DEX Climbing or bouldering session
r STR CON Swim a kilometre
r STR CON Ten-kilometre walk
r STR WIS Work out every day this week
r STR CON Run 5 km without stopping
r STR 20,000 steps in a day
r STR DEX Try a new sport
e STR CON Run 10 km
e STR CON Ride 100 km
e STR 100 push-ups in one session
e STR Your first unassisted pull-up
e STR CHA Enter a fun run or community race
e STR CON Swim 3 km
e STR WIS Train consistently for a month
l STR CON Run a half marathon
l STR CON Run a marathon
l STR CON Finish a triathlon
l STR WIS Complete a 12-week training program
l STR CON Hit your goal weight or fitness test

[housework]
*c DEX Do the dishes
c DEX Wipe down the kitchen benches
c DEX Take out the bins
*c DEX Tidy the desk
c DEX Put away clean laundry
c DEX Quick 10-minute tidy
c DEX Empty the dishwasher
c DEX Sweep the floor
c DEX Clean the bathroom sink and mirror
c DEX Water the indoor plants
c DEX Hang out a load of washing
c DEX WIS Clear the kitchen table
c DEX Wipe the stovetop
c DEX Make the house smell nice (open up, candles, flowers)
c DEX Clear the couch and coffee table
c DEX Wipe down light switches and door handles
c DEX Sort the recycling
c DEX Put shoes and coats away
u DEX Laundry, washed to folded
u DEX STR Vacuum the house
u DEX STR Mop the floors
u DEX Clean the bathroom
u DEX Clean the toilet
u DEX Change the bed sheets
u DEX Clean out the fridge
u DEX Clean the microwave and oven door
u DEX WIS Declutter one drawer
u DEX Dust the shelves and surfaces
u DEX Iron a week of shirts
u DEX STR Wash the windows
u DEX Clean the shower screen
u DEX Wash the bath mats and towels
u DEX Clean the kitchen sink and drain
u DEX WIS Tidy the linen cupboard
u DEX Clean the skirting boards
u DEX STR Shake out the rugs
r DEX STR Clean a whole room properly
r DEX Clean the oven
r DEX WIS Declutter a whole wardrobe
r DEX STR Clean behind and under the furniture
r DEX WIS Sort and donate a box of stuff
r DEX Defrost and clean the freezer
r DEX STR Wash the curtains or blinds
r DEX WIS Organise the pantry
r DEX Clean the range hood and filters
r DEX STR Flip and vacuum the mattress
r DEX WIS Sort the paperwork drawer
e STR DEX Deep-clean the house
e DEX WIS Declutter the garage or shed
e DEX STR Steam-clean the carpets
e DEX WIS Declutter a whole category: clothes, books or papers
e DEX STR Spring-clean every room in one weekend
l DEX WIS Declutter the entire house
l STR DEX Move house
l DEX WIS Keep the house tidy every day for a month

[cooking]
c DEX CON Pack a healthy lunch
c DEX CON Make a healthy breakfast
c CON Eat a home-cooked meal
c DEX Plan tonight's dinner
c DEX Make a smoothie
c DEX CON Make a salad
c DEX WIS Write the shopping list
c DEX Use up leftovers
c DEX Make a proper pot of coffee or tea
c DEX CON Cut up fruit and veg for snacks
c DEX Make a sandwich worth bragging about
c DEX CON Cook eggs three different ways
c DEX Toast and grind your own spices
u DEX CON Cook a proper meal
u DEX Bake bread
u DEX Bake a cake or biscuits
u DEX CON Make soup from scratch
u DEX WIS Plan the week's meals
u DEX Make pasta sauce from scratch
u DEX CON Cook a vegetarian dinner
u DEX CHA Cook dinner for someone
u DEX Cook with an ingredient you've never used
u DEX Make homemade pizza
u DEX CON Make a big batch to freeze
u DEX Make a stir-fry with whatever's in the fridge
u DEX Make your own salad dressing
u DEX CON Make a slow-cooker meal
u DEX Make pancakes or waffles from scratch
u DEX Grill or barbecue a meal
r DEX CON Cook something new
r DEX CON Meal prep lunches for the week
r DEX Make fresh pasta by hand
r DEX Bake sourdough
r DEX INT Learn a new cooking technique
r DEX CHA Cook a three-course dinner
r DEX Make stock or curry paste from scratch
r DEX WIS Cook every dinner at home this week
r DEX Make dumplings from scratch
r DEX Bake a pie or tart from scratch
r DEX INT Cook a dish from a cuisine you've never tried
r DEX Make jam, pickles or preserves
e DEX CHA Host friends for dinner
e DEX INT Master a signature dish
e DEX Cook a full roast with all the trimmings
e DEX CHA Cater a party or big family meal
e DEX INT Raise your own sourdough starter
e DEX Make a layered celebration cake
e DEX WIS Cook a new recipe every week for a month
l DEX CHA Cook a holiday feast for the family
l DEX INT Complete a cooking course
l DEX INT Write your own recipe book

[garden]
c DEX Water the garden
c DEX Pull weeds for 10 minutes
c DEX Check the veggie patch
c DEX STR Sweep the paths and deck
c WIS Spend 15 minutes outdoors
c DEX Fill the bird bath
c DEX Pick herbs from the garden
c DEX STR Rake leaves
c DEX Deadhead the flowers
c DEX Empty the kitchen scraps into the compost
c DEX Check plants for pests
c DEX Move pot plants into better light
u DEX STR Mow the lawn
u DEX Plant something new
u DEX STR Weed a whole garden bed
u DEX Prune the shrubs
u DEX Repot a plant
u DEX STR Turn the compost
u DEX Sow seeds
u DEX Fertilise the garden
u DEX STR Edge and trim the lawn
u DEX Harvest from the veggie patch
u DEX Take cuttings to propagate
u DEX Clean and oil the garden tools
u DEX STR Clear out a weedy corner
u DEX WIS Start a seed tray indoors
r DEX STR Build a raised garden bed
r DEX STR Clean the gutters
r DEX STR Pressure-wash the driveway or deck
r DEX Plant a fruit tree
r DEX WIS Plan the next planting season
r DEX STR Mulch the whole garden
r DEX Set up drip irrigation
r DEX WIS Set up a worm farm or compost bay
r DEX Build a trellis for climbers
r DEX STR Re-turf a bare patch of lawn
e DEX WIS Grow something from seed to harvest
e DEX STR Landscape a section of the garden
e DEX STR Build a garden shed or pergola
e DEX WIS Plant a native garden for birds and bees
e DEX STR Put in a new garden path
l DEX WIS Grow enough veg to skip buying it for a month
l DEX STR Transform the whole backyard

[pets]
c CHA CON Feed the dogs
c STR CHA Play fetch with the dogs
c DEX Refill the water bowls
c DEX Pick up after the dogs in the yard
c CHA Practise a trick with the dogs
c DEX Brush the dogs
c CHA Cuddle time with the pets
c CHA WIS Five minutes of recall practice
c DEX Check the dogs for ticks and burrs
c CHA Give the dogs a puzzle toy or snuffle mat
*u STR CHA Take the dogs to the park
u STR Long walk with the dogs
u DEX Bath the dogs
u DEX Wash the pet bedding
u DEX WIS Trim the dogs' nails
u CHA WIS Training session with the dogs
u DEX Clean the dog bowls and feeding area
u STR CHA Take the dogs to the beach
u DEX WIS Restock pet food and supplies
u CHA Play date with other dogs
u DEX Make homemade dog treats
u STR CHA Run or ride with the dogs
u DEX Clean the dogs' teeth
r CON WIS Vet check-up for the pets
r STR CHA Dog hike on a new trail
r CHA WIS Teach the dogs a new trick
r DEX Flea, tick and worming treatment
r DEX Full groom for the dogs
r CHA DEX Take great photos of the pets
r CHA Dog-friendly day out
r DEX WIS Pet-proof a room or the yard
r CHA STR Try a dog sport (agility, scent work)
e CHA WIS Finish an obedience course
e STR CHA Weekend away with the dogs
e DEX STR Build a kennel or dog run
e CHA WIS Fix a problem behaviour for good
l CHA WIS Train the dogs to reliable off-lead recall
l CHA Foster or adopt a rescue animal

c DEX Rotate the dogs' toys
u CHA DEX Take the dogs somewhere they've never been

[work]
*c CHA Reply to messages and emails
c WIS Write today's top three priorities
c INT 25-minute focus session
c WIS Tidy the computer desktop and downloads
c CHA WIS Send a status update to a client or team
c WIS Close all the tabs you don't need
c INT WIS Set a timer and work without distractions
c WIS Review yesterday's notes
c CHA Answer one email you've been avoiding
c INT Learn a new keyboard shortcut
*u WIS Plan tomorrow
u INT Two focus sessions back to back
u INT WIS Inbox zero
*u CHA INT Apply for a freelance gig
u CHA Follow up on a lead
u WIS Review the week's calendar
u INT CHA Update your LinkedIn profile
u INT Polish your CV
u CHA Reach out to an old colleague
u INT Write a cover letter
u WIS INT Write up meeting notes and actions
u CHA WIS Ask for feedback on your work
u INT Finish a task you've been putting off
u WIS Organise your project folders
u CHA Thank someone for their help at work
*r INT Two hours of deep work on a project
r CHA INT Send a proposal or pitch
r CHA Attend a networking event or meetup
r INT CHA Do a job or client interview
*r WIS Weekly review and plan
r INT Finish a work project milestone
r CHA WIS Negotiate a rate or salary
r INT WIS Set quarterly career goals
r CHA Coffee chat with someone in your field
r INT Four hours of deep work in a day
r CHA INT Apply for three jobs or gigs
e CHA WIS Land a new client
e INT CHA Get a job offer
e INT Finish a major project
e CHA INT Give a talk or presentation
e INT CHA Publish a portfolio piece or blog post
e INT WIS Learn a skill that gets you paid more
l INT CHA WIS Deliver a paid freelance project end to end
l CHA WIS Land a long-term contract
l INT WIS Hit a full year of income goals

[business]
c WIS Log your hours
c WIS Check for unpaid invoices
c INT CHA Check the freelance job boards
c CHA Reply to a client within the hour
c WIS Log business expenses
c CHA Comment on a contact's post
c WIS Update your project tracker
c CHA Save a promising lead for later
c INT Bookmark a site you'd love to build for
u WIS Send an invoice
u CHA Pitch one potential client
u WIS Back up work files
u INT Update your portfolio page
u CHA Ask a happy client for a testimonial
u WIS Review your rates
u CHA INT Write a LinkedIn post
u WIS Organise receipts for tax
u INT WIS Write a proposal template
u CHA Join a freelancer community or forum
u CHA Chase an overdue invoice politely
u INT Research a niche you could serve
u CHA Send a project wrap-up email
r INT CHA Write a portfolio case study
r WIS Quarterly tax prep
r INT DEX Redesign your portfolio site
r CHA Get a referral from a past client
r WIS Set up a business bank account
r INT WIS Write a services and pricing page
r CHA INT Cold-email ten prospects
r WIS Create a contract template
r INT Automate a repetitive business task
r CHA Finish a client project ahead of schedule
e CHA WIS Sign a retainer client
e INT CHA Launch your freelance website
e WIS Register a business name and ABN
e CHA INT Get a five-star review
e INT DEX Build a template, course or plugin to sell
e CHA WIS Double your rate with a new client
l INT CHA DEX Launch a product that makes its first sale
l WIS CHA Earn a full month's income from freelancing
l CHA WIS Book out a whole month in advance

[learning]
*c INT Read for 15 minutes
c INT Watch an educational video
c INT Learn five new words in another language
c INT Listen to an educational podcast
c INT WIS Review your notes
c INT One lesson on a learning app
c INT Look up something you've wondered about
c INT Flashcard review session
c INT Learn one new fact and tell someone
c INT Read a Wikipedia article end to end
c INT WIS Write down one thing you learned today
*u INT Read a chapter of a technical book
u INT 30 minutes of language practice
u INT Take notes on an article
u INT Watch a lecture or talk
u INT WIS Summarise what you learned today
u INT Study for an hour
u INT CHA Explain something you learned to someone
u INT Crossword or logic puzzle
u INT Read a long-form article
u INT DEX Follow a hands-on tutorial
u INT Practise touch typing for 15 minutes
u INT WIS Make a mind map of a topic
*r INT Finish a course module or tutorial
r INT WIS Write a one-page summary of a book
r INT Study for three hours
r INT CHA Hold a conversation in another language
r INT Pass a quiz or practice exam
r INT CHA Attend a workshop or class
r INT Learn the basics of a new subject
r INT WIS Read a classic you've always meant to
r INT Memorise something worth knowing by heart
*e INT WIS Finish a book
e INT Complete an online course
e INT Pass an exam
e INT CHA Teach a class or workshop
e INT WIS Read five books in a month
e INT Study every day for a month
*l INT WIS Earn a certification
l INT Become conversational in a new language
l INT WIS Read 24 books in a year
l INT Finish a degree or diploma

[coding]
c INT Commit code today
c INT Fix a small bug
c INT Solve a coding kata
c INT Read some documentation properly
c INT WIS Write tests for one function
c INT Tidy up a messy function
c INT Review a pull request
c INT Update a project's dependencies
c INT WIS Write a clear commit history today
c INT Delete dead code
c INT Close an old GitHub issue
*u INT 30 minutes of coding practice
u INT Solve a medium LeetCode problem
u INT Learn a new library or API
u INT WIS Refactor a module
u INT Write documentation for a project
u INT CHA Answer a question on a forum or Discord
u INT Work through a tutorial chapter
u INT Write a script to automate something
u INT DEX Customise your dev setup
u INT Try a new language feature
u INT WIS Write a devlog entry
u INT Profile and speed up slow code
u INT Learn a new Git trick
r INT Ship a feature
r INT Build a small tool from scratch
r INT CHA Contribute to an open-source project
r INT Learn the basics of a new language
r INT Finish a side project milestone
r INT DEX Build a game prototype
r INT Solve a hard LeetCode problem
r INT WIS Set up CI and automated tests
r INT Add a feature to a WoW addon
r INT Get test coverage over 80% on a project
r INT DEX Build a working UI for a project
*e INT DEX Ship an update to a side project
e INT Build and deploy a web app
e INT CHA Get a pull request merged into open source
e INT DEX Finish a game jam
e INT Publish an addon or plugin for others
e INT WIS Rewrite a project the right way
*l INT CHA DEX Launch a finished project publicly
l INT DEX Release a game
l INT CHA Get 100 users or stars on something you built

[creative]
c DEX Sketch for 10 minutes
c DEX Take a photo of something beautiful
c DEX INT Practise an instrument for 15 minutes
c WIS Free-write for 10 minutes
c DEX Edit one photo
c INT WIS Jot down a creative idea
c DEX Play music just for fun
c DEX Doodle a character or creature
c DEX Colour or ink a sketch
c INT Write a haiku or short poem
u DEX Draw something from life
u DEX INT Practise an instrument for an hour
u DEX Photo walk with the camera
u INT WIS Write 500 words
u DEX Paint something
u DEX Learn a new song
u DEX INT Design something in a graphics app
u DEX Make a craft project
u DEX Make a short video
u DEX CHA Share your work online
u INT DEX Model something in 3D
u DEX Practise lettering or calligraphy
u INT DEX Build a level or map for a game
r DEX Finish a drawing or painting
r INT WIS Write 2,000 words
r DEX INT Compose or record a piece of music
r DEX Edit a short film or video
r DEX CHA Collaborate on a creative project
r DEX INT Design a poster or logo
r DEX Finish a woodworking or craft project
r INT WIS Finish a short story
r DEX INT Create a pixel-art sprite sheet
e DEX CHA Perform in front of an audience
e INT WIS Finish a long-form draft
e DEX CHA Exhibit or sell a piece of your work
e DEX Fill a whole sketchbook
e DEX INT Release a song or EP
e DEX Make a short film
l INT WIS Finish writing a novel
l DEX CHA Hold an exhibition or gig
l DEX INT Release an album or art book

[social]
c CHA Text a friend to check in
c CHA Share something that made you think of a friend
c CHA Say thank you to someone properly
c CHA Compliment someone sincerely
c CHA Dinner conversation with phones away
c CHA Message a family member
c CHA Wish someone a happy birthday
c CHA Reply to a message you've left too long
c CHA WIS Really listen without checking your phone
c CHA Send a voice message instead of a text
*u CHA Call a friend or family member
u CHA Catch up with a neighbour
u CHA DEX Write a card or letter by hand
u CHA Video call someone far away
u CHA Plan a get-together
u CHA STR Go for a walk with a friend
u CHA Play a board game or video game with others
u CHA WIS Have a meaningful conversation
u CHA Help a friend with something
u CHA Introduce two people who should know each other
u CHA Join a group chat conversation properly
*r CHA Catch up with a friend in person
r CHA Family dinner
r CHA WIS Reconnect with an old friend
r CHA Date night
r CHA Go to a party or social event
r CHA DEX Buy or make a thoughtful gift
r CHA Visit grandparents or older relatives
r CHA Join a club or group
r CHA Say yes to an invitation you'd usually skip
e CHA Host a games night
e CHA Organise a group outing
e CHA WIS Patch up a strained relationship
e CHA Make a new friend
e CHA STR Weekend trip with friends
l CHA WIS Plan a big surprise for someone you love
l CHA Organise a reunion

u CHA Schedule a call with someone overseas
r CHA Celebrate a friend's win properly
e CHA DEX Throw a birthday party

[money]
*c WIS Check the budget
c WIS Track today's spending
c WIS No-spend day
c WIS Check the bank accounts for anything odd
c WIS Move a little into savings
c WIS Skip an impulse purchase
c WIS CON Bring lunch instead of buying it
c WIS Note one money win today
c WIS Check a price before you buy
u WIS Review the week's spending
u WIS Pay the bills
u WIS Cancel an unused subscription
u WIS Sell something you don't use
u WIS INT Read about personal finance
u WIS Update the budget spreadsheet
u WIS Check your super balance
u WIS Plan a big purchase properly
u WIS CHA Negotiate a bill down
*r WIS Review budget and invoices
r WIS Switch to a cheaper provider
r WIS Full monthly money review
r WIS INT Set up an automatic savings transfer
r WIS No-spend week
r WIS Lodge your tax return
r WIS INT Make an investment plan
r WIS Pay off a debt
r WIS Consolidate or close old accounts
e WIS Build a one-month emergency fund
e WIS Pay off a credit card
e WIS INT Start investing
e WIS Save for a big goal and buy it outright
e WIS No-spend month on non-essentials
l WIS Build a six-month emergency fund
l WIS Become debt-free

c WIS Save the spare change
u WIS Compare prices before a big shop
u WIS Use a voucher or gift card before it expires
r WIS Write a savings goal plan
r WIS INT Learn how your super is invested
e WIS Hit a savings goal

[admin]
c WIS Open and sort the mail
c WIS File a document
c WIS Book an appointment
c WIS Reply to an official letter or email
c WIS Update the calendar
c WIS Back up your phone photos
c WIS Delete old files and screenshots
c WIS Charge everything before bed
c WIS Write tomorrow's to-do list
u WIS Do the grocery shop
u WIS Run three errands in one trip
u WIS Return something you borrowed
u WIS Renew a licence or registration
u WIS Back up your computer
u WIS Sort out an insurance or warranty claim
u WIS Update your passwords
u WIS Post or drop off a parcel
u WIS Pick up a prescription
u WIS CHA Make the phone call you've been avoiding
u WIS Unsubscribe from ten mailing lists
u WIS Return or exchange a purchase
r WIS Clear the admin backlog
r WIS Organise all your important documents
r WIS Renew a passport
r WIS Turn on two-factor for important accounts
r WIS Digitise a box of paperwork
r WIS Sort out a long-running bill or dispute
r WIS Update your address everywhere it matters
e WIS Write or update your will
e WIS Get every account and password organised
e WIS Clear an entire year of paperwork
l WIS Get all your life admin up to date

c WIS Clear out your wallet or bag
c WIS Pay a bill the day it arrives
u WIS Book the car registration or service
u WIS Sort out your phone or internet plan
u WIS Fill in a form you've been putting off
r WIS Make a household folder for manuals and warranties
r WIS Plan the next month in the calendar
e WIS Put every regular bill on automatic payment

[mindfulness]
c WIS Meditate for 10 minutes
c WIS Write three things you're grateful for
c WIS Five slow, deep breaths when stressed
c WIS CON Phone-free hour
c WIS Notice and name how you're feeling
c WIS CON Mindful walk without headphones
c WIS Five minutes watching the sky or the sea
c WIS Body scan before sleep
c WIS Savour a meal without screens
c WIS Set an intention for the day
*u WIS CON No social media before noon
u WIS Meditate for 20 minutes
u WIS Reflect on the week
u WIS CON Digital detox evening
u WIS Read something philosophical or spiritual
u WIS Set intentions for the week
u WIS Write a letter to your future self
u WIS CON Guided relaxation or yoga nidra
u WIS CHA Random act of kindness
u WIS Sit in silence for 15 minutes
u WIS Do nothing in a park for half an hour
r WIS Let go of a grudge
r WIS Meditate every day this week
r WIS CON Spend a full day offline
r WIS Deep reflection on your values and goals
r WIS STR Two hours walking in nature
r WIS Attend a meditation class or group
e WIS 30-day meditation streak
e WIS CON Silent retreat day
e WIS Write a personal mission statement
l WIS CON Multi-day retreat
l WIS 100 days of meditation

c WIS Mindful tea or coffee break
c WIS Name five things you can see, hear and feel
u WIS Journal about something that's bothering you
u WIS List things you're proud of
u WIS CON Ten minutes of breathing exercises
r WIS A whole day without complaining
r WIS Forgive yourself for a mistake and move on
e WIS Gratitude journal every day for a month

[hobbies]
c DEX WIS Identify a bird you saw today
c INT Play a game just for fun
c DEX Listen to an album start to finish
c INT Daily crossword or Wordle
c DEX WIS Log a sighting on your bird list
c INT WIS Read a chapter of a novel
c CHA Chat in a hobby community
*u DEX STR Go birding with the camera
u INT Gaming session with a goal in mind
u DEX INT Build part of a LEGO or model kit
u DEX Jigsaw puzzle session
u INT CHA Tabletop or board game
u DEX Try a new hobby for an hour
u DEX STR Go fishing
u WIS INT Watch a documentary
u DEX Learn a card or magic trick
u DEX Clean and maintain your camera gear
u DEX WIS Sort and tag a batch of photos
*r DEX CHA Edit and share a set of bird photos
r DEX STR Birding trip somewhere new
r DEX Finish a jigsaw puzzle
r DEX INT Finish a model kit
r INT Beat a challenging game or boss
r CHA INT Trivia night
r DEX Learn to juggle three balls
r DEX WIS Photograph a bird in flight, sharp
e DEX WIS Photograph 50 different bird species
e INT Complete a game 100%
e DEX STR Chase a rare bird reported nearby
e CHA INT Run a tabletop campaign session
*l DEX WIS Photograph a bird you've never seen before
l DEX WIS Reach 300 species on your life list
l INT Reach the top rank or max level in a game

c DEX Practise a hobby skill for ten minutes
u INT Read a hobby magazine or blog
u CHA Go to a hobby meetup
r DEX INT Start a new hobby project
r DEX CHA Enter a photo competition
e DEX Get good at a new hobby
e CHA DEX Win a competition or award

[community]
c CHA Leave a kind review for a local business
c CHA Pick up litter on your walk
c CHA Check in on a neighbour
c CHA Share a local fundraiser
c CHA Buy from a local small business
c CHA Thank a service worker properly
c CHA Leave a kind comment for a creator you enjoy
c CHA Let someone go ahead of you
u CHA WIS Donate a bag of clothes or goods
u CHA Volunteer for an hour
u CHA Donate to a cause you care about
u CHA INT Help a beginner learn something
u CHA Help a neighbour with a job
u CHA Support a friend's project or business
u CHA DEX Cook a meal for someone who needs it
u CHA Introduce yourself to a neighbour
u CHA INT Teach a kid something useful
r CHA STR Join a clean-up event
r CHA CON Give blood
r CHA Volunteer for a full day
r CHA INT Mentor someone
r CHA Attend a community meeting
r CHA Fundraise for a cause
r CHA DEX Fix something for someone for free
e CHA INT Run a free workshop for your community
e CHA Volunteer every week for a month
e CHA STR Organise a community event
e CHA CON Donate plasma or join the bone-marrow registry
l CHA Volunteer regularly for a year
l CHA WIS Start a community group or initiative

c CHA Hand in a lost item
c CHA Greet people on your walk
u CHA Write to your local representative about an issue
u CHA Offer a skill on a community noticeboard
u CHA DEX Stock a street library with books
r CHA Help run a kids' sports session
r CHA Organise a working bee
r CHA STR Help someone move house
e CHA Sponsor a child or animal for a year
e CHA INT Build a free website or tool for a charity

[adventure]
c STR WIS Explore a street you've never walked down
c WIS Try a café or shop you've never visited
c CHA Eat something you've never tried
c WIS Look up a local spot to explore
c STR WIS Take a different route on your walk
u STR WIS Day trip somewhere new
u STR WIS Bushwalk on a new trail
u CHA WIS Visit a museum or gallery
u STR Swim at the beach
u WIS Plan a trip
u STR DEX Kayak or paddleboard
u CHA WIS Go to a market or festival
u WIS DEX Watch the sunrise or sunset somewhere special
u WIS INT Go stargazing
r WIS CHA Weekend trip away
*r STR WIS Long hike somewhere new
r STR DEX Try a new adventure sport
r WIS Visit a national park
r CHA WIS Concert or live show
r STR DEX Snorkel a reef
r STR CON Overnight hike or camping trip
e STR WIS Climb a mountain
e WIS CHA Travel to another state
e STR DEX Learn to surf
e WIS CHA Travel solo somewhere new
e STR CON Ride a long-distance trail
l STR CON WIS Multi-day hike
l WIS CHA Travel overseas
l STR WIS Complete a famous long-distance walk

c WIS Visit a new spot to watch birds or clouds
c STR Walk to a lookout
u STR DEX Ride a new bike trail
u CHA Try a one-off class (pottery, dance, climbing)
u STR Swim in a river, lake or rock pool
u WIS Visit a nearby town you've never been to
r STR CON Sunrise hike
r CHA WIS Road trip with no fixed plan
r STR DEX Go horse riding
e STR DEX Go scuba diving
e WIS CHA See a natural wonder (whales, glow-worms, aurora)

[maintenance]
c DEX Fix a small thing around the house
c DEX Replace a light bulb
c DEX Tighten a loose screw or handle
c DEX Check the tyre pressure
c DEX Oil a squeaky hinge
c DEX WIS Test the smoke alarms
c DEX Top up the windscreen washer
c DEX Charge or swap batteries in the remotes
u DEX Wash the car
u DEX Check the car's oil and water
u DEX Assemble a piece of furniture
u DEX Patch a hole in the wall
u DEX Clean the BBQ
u DEX Fix a leaky tap
u DEX Sharpen the kitchen knives
u DEX STR Clean out the car
u DEX Change the air-con or vacuum filters
u DEX Sew on a button or fix a hem
u DEX Unblock a drain
r DEX Service the bike
r DEX INT Fix an electronic gadget
r DEX Get the car serviced
r DEX STR Build a shelf or storage
r DEX Re-seal the shower or bath
r DEX INT Learn a new DIY skill
r DEX Replace a tap, handle or fitting
*e DEX WIS Fix something that's been broken for ages
e DEX STR Paint a room
e DEX STR Build a piece of furniture
e DEX Restore an old piece of furniture
e DEX INT Build your own PC
l DEX STR Renovate a room
l DEX INT Build something big from scratch: deck, shed or cabin
c DEX Wipe down the car's interior
u DEX Check the spare tyre
u DEX Touch up paint scuffs
r DEX Replace a toilet seat or cistern part
r DEX STR Pressure-wash the outdoor furniture
r DEX INT Set up smart lights or plugs
e DEX STR Tile a splashback
"""
CATALOGUE = parse_catalogue(_CATALOGUE_TEXT)
_CATALOGUE_BY_TITLE = {item.title.casefold(): item for item in CATALOGUE}


def guess_category(title: str) -> Category:
    """Work out a task's category from the catalogue or the words in its title."""
    known = _CATALOGUE_BY_TITLE.get(" ".join(title.split()).casefold())
    if known is not None:
        return known.category
    words = re.findall(r"[a-z]+", title.lower())
    for category, keys in _CATEGORY_KEYWORDS.items():
        if any(word.startswith(key) for word in words for key in keys.split()):
            return category
    return Category.OTHER


REGULAR_WINDOW_DAYS = 60
REGULAR_MINIMUM = 8
CHALLENGE_COUNT = 4
_CHALLENGE_WEIGHTS = {
    Rarity.COMMON: 1.0,
    Rarity.UNCOMMON: 2.0,
    Rarity.RARE: 3.0,
    Rarity.EPIC: 2.0,
    Rarity.LEGENDARY: 1.0,
}
JOURNAL_TASK_TITLE = "Keep the journal"
