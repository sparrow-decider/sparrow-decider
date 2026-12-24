"""The 600 topic-routing requests that `sparrow-decider bench` scores. Generated: do not edit.

Source: Amazon MASSIVE 1.1, en-US test split, https://github.com/alexa/massive, licensed CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes: 600 utterances were sampled and each was
turned into a pick-one question over the 18 assistant domains; the short descriptions of the
domains are ours. No Sparrow model trained on MASSIVE.

Made by bench/massive/make_bench_data.py from bench/massive/massive_domain.jsonl.
"""
QUESTION = {
 "type": "choice",
 "instructions": "Which assistant domain should handle this request?",
 "criteria": {
  "social": "social media posts and complaints to companies",
  "transport": "trains, taxis, tickets and traffic",
  "calendar": "events, reminders and the calendar",
  "play": "music, radio, podcasts, audiobooks and games",
  "news": "news headlines and updates",
  "datetime": "the current time, date and time zones",
  "recommendation": "recommend places, events or movies",
  "email": "read, send or manage email",
  "iot": "smart home devices: lights, plugs, vacuum, coffee machine",
  "general": "jokes, repeats, greetings, small talk",
  "audio": "volume and muting",
  "lists": "to-do and shopping lists",
  "qa": "facts, definitions, maths, stocks, currency",
  "cooking": "recipes and cooking",
  "takeaway": "order or ask about takeaway food",
  "music": "music likes, settings and info",
  "alarm": "set, remove or list alarms",
  "weather": "weather forecasts"
 }
}

# one request a line: the right domain, a bar, the state
CASES = [tuple(line.split("|", 1)) for line in """\
iot|user: make a coffee
calendar|user: remind me to pick up mark at the airport at six p. m.
calendar|user: remind me to get the oil changed
audio|user: change volume to thirty five percent
play|user: play some good song from my play list
calendar|user: schedule a meeting with the accounting department on two thirty p. m. on friday
lists|user: show me the contents of the list
play|user: i need some rap
email|user: reply to email
datetime|user: if it's sunrise in stockholm what time is it in okinawa
recommendation|user: find an oscar nominee movie
iot|user: turn off the socket
weather|user: is it going to be sunny next tuesday
email|user: check new emails
weather|user: what is the chance of precipitation in todays weather
general|user: hey olly i missed you
calendar|user: erase that from my calendar
social|user: facebook
weather|user: should i bring a jacket with me tonight
datetime|user: tell me today's date
calendar|user: remind me to contact old friends that i have not talked with in six months before they pass
recommendation|user: show me nearby musical events
datetime|user: what is the date for next tuesday
general|user: what sound does a dog make
audio|user: don't talk until i ask you to
calendar|user: remove my appointment with my doctor on saturday please
qa|user: list me the stock of apple right now
social|user: olly tweet apple that the iphone doesn't work
iot|user: turn off the bathroom light please
email|user: who mailed me yesterday
news|user: olly if any new news comes out about the flood can you let me know right away
datetime|user: if it's five am in berlin what time is it here
email|user: have i received new emails in the last ten minutes
datetime|user: what time is it in london
play|user: play my playlist party songs
weather|user: olly what is the weather forecast for today
calendar|user: add a meeting at the office with brian for three p. m. on tuesday
calendar|user: mention event in calendar with others
general|user: i helped a poor needy today olly
cooking|user: how do i make pizza
calendar|user: do i have anything set for the fourth of july this year
audio|user: clear data
calendar|user: make a repeating reminder for this calendar event
datetime|user: what day of the week was december four one thousand nine hundred and eighty two
play|user: music
weather|user: what's this week's weather
play|user: play
music|user: find out what song this is and tell me the name
play|user: could you please play the classical music for me
calendar|user: delete event from calendar
calendar|user: please remind me to call mom in half an hour
takeaway|user: can you please order some food for me
qa|user: what's ten percent off forty dollars
calendar|user: can you remind my next meeting with my boss one hour before it will happen
general|user: new gadgets
general|user: tell me the funniest joke that was ever told
calendar|user: remind me to call mom every tuesday at ten am
iot|user: brighten up the lighting
news|user: what are the headlines on c. n. n.
datetime|user: olly what day of the week is halloween
transport|user: book a cab to office for me
calendar|user: what is going on on december fourth
calendar|user: please modify my calendar with this event
play|user: play radio with nonstop songs
recommendation|user: please show me marathon nearby me
iot|user: switch off the lights
play|user: play the song major tom by david bowie
alarm|user: olly set alarm for reminder
qa|user: look up the number of people living in miami florida
calendar|user: on monday the twentieth i need to have a conversation with greg about our weekend trip
play|user: could you please play the song from the artist madonna
email|user: please compose a new email to coworker
weather|user: yes or no tomorrow's temperature is to be hot
iot|user: alexa turn the lights down to seven
datetime|user: august fifteenth is what day of the week
play|user: play next episode of podcast
play|user: i want to listen to a sports podcast
iot|user: turn up the brightness
news|user: what is the latest update on the new york bridge proposal
audio|user: can you change the volume at
email|user: email naty for her birthday
news|user: go to the washington post website
iot|user: can you please make a coffee
iot|user: stop start the juice
email|user: find naty from my contacts and send her an email
weather|user: tell me about this week's weather
news|user: elections in up
play|user: please play some jazz music
audio|user: do not talk
email|user: send email to new contact
play|user: open games
email|user: add this person's email
email|user: check most current emails
calendar|user: send me a reminder of my meeting with tom next friday
calendar|user: open a reminder about next weeks managers meeting on tuesday
play|user: tune in to eight hundred and ninety seven f. m.
music|user: song title
qa|user: suffering consequences
qa|user: how have megatel shares done last week
play|user: f. m. ninety three point five radio songs
datetime|user: hey siri what's the time
weather|user: what is the weather in pittsburgh
email|user: what is a work phone number of emilia
email|user: send mom an email now
news|user: could you please find me the latest news from a source that i do not usually go to
datetime|user: what date is it today
play|user: can i get delilah on the radio in the bedroom
recommendation|user: please let me know the dog shows events going on in my home town
lists|user: create a playlist
play|user: i want you to go to hot one hundred and five on the radio
weather|user: is it going to rain on monday
calendar|user: what are my pending tasks
email|user: compose a reply to last email
general|user: what's jlo up to
music|user: what kind of music do you think i like
iot|user: make the light in here redder
datetime|user: what is the current time in chennai
calendar|user: get rid of all events with jeff
calendar|user: when is my brunch with jennifer
transport|user: how to get somewhere
news|user: get me the popular news from b. b. c.
iot|user: turn off the porch light
play|user: can you play rock music for the next hour
calendar|user: tell me something to remind this week
alarm|user: what times are my alarms set for
iot|user: turn off the bathroom lights
calendar|user: add my car payment on the twelfth in my calendar
play|user: let's play music hits
weather|user: tell me what the weather is doing in grand rapids mi right now
music|user: title of song
qa|user: what is googs current price
alarm|user: turn off the alarm
calendar|user: did you place the reminder about the meeting for tomorrow
iot|user: make it brighter in here
music|user: i never want to hear that song again
calendar|user: what information do i have on reminders
lists|user: make a grocery list please
email|user: email my appointments to reschedule
weather|user: how is it outside today
qa|user: how would you describe a ball
audio|user: mute for fifteen minutes
iot|user: please activate my coffee pot for me
play|user: new pop music
email|user: quick reply to jack so please send a mail
general|user: tell me something i can do to help my community today
news|user: news from c. n. n.
calendar|user: set a reminder to notify me one hour before lunch meeting
play|user: start the next episode
audio|user: speaker volume increase
calendar|user: what events are upcoming today
general|user: i need to buy gas
email|user: please find a contact number of jayesh and tell me
lists|user: i have my clothes list
iot|user: no lights in the kitchen
music|user: what artist is this
alarm|user: list current set alarms
play|user: please begin clash of clans
qa|user: when was the bolshoi theater constructed
calendar|user: delete all the events in my calendar
general|user: what mistakes do you usually make
iot|user: shut off the socket
datetime|user: display the local time of london at this moment
audio|user: turn off the sounds
iot|user: and the darkness has fallen
general|user: i would like it to be able to compute answer from search results like wolfram alpha does
calendar|user: set first week of june as holiday in my calendar
play|user: play the oldies station
lists|user: list items on my work list
music|user: don't play this song again
news|user: i want to hear the last news from c. n. n.
transport|user: show me the train schedules to the metropolitan opera house
play|user: start music app and play a song for me
calendar|user: i want to make a note on my calendar for the event tomorrow at the library
transport|user: book a ticket to ny by train
calendar|user: hey cancel all my other meetings and calls for second march as it is jim's birthday tag it as an event in your calendar
play|user: play my favorites
play|user: start celine dion songs
play|user: play ping pong
iot|user: please turn up the screen brightness all the way
iot|user: can you make some coffee
alarm|user: disable alarm for three p. m.
play|user: play game with me
email|user: please say to the email that sent me george i need the money now it's urgent
cooking|user: what's the easiest way to cook pasta
qa|user: describe what a sphere is
iot|user: start a pot of coffee please
qa|user: answer for three times four
calendar|user: remind me to pick up linda at five in the evening on seventh
calendar|user: remind me on fifth march of every year to arrange wedding anniversary presents
music|user: save this song to playlist
lists|user: remove that item
alarm|user: turn on an alarm for three thirty p. m. today
email|user: tell me if i have any new messages in my inbox
qa|user: tell me the current price of exxon mobil stock
social|user: new updates
news|user: is there any news about the presidency
calendar|user: make sure there is no events on my calendar
email|user: search nandy
email|user: check emails from john
email|user: reply this mail
takeaway|user: is dinner ready yet
recommendation|user: are there any free events on in my area today
play|user: coordinate all pop song genres
news|user: i want to see the news
qa|user: the definition of life
lists|user: read what is on my list
transport|user: get me a uber
recommendation|user: what's happening around me
alarm|user: make an alarm for the meeting with bob at seven today
weather|user: should i wear sandals or shoes with socks
calendar|user: what reminders do i still have
play|user: play me this mornings show from one hundred and one point nine
general|user: what i like today
cooking|user: can i get a recipe for tuna
weather|user: what is the weather in beijing
transport|user: how do i get to the mall
email|user: check for me new emails received from sara
email|user: check for emails from my employer
news|user: anything interesting from bob's news
email|user: any mail from amazon today
play|user: start b. b. c. radio
email|user: remember this email
calendar|user: delete events from calendar
alarm|user: cancel alarm
alarm|user: please set the alarm for next friday at six thirty am
qa|user: find a description about a samsung t. v.
alarm|user: get me up in half an hour
news|user: what are the trending articles on the new york times
general|user: my day was extremely hard
datetime|user: what day of the week does christmas fall on this year
calendar|user: set lunch every day at twelve thirty
qa|user: who won the presidential election this year
email|user: hey reply a mail which i received
email|user: any lighting news emails
qa|user: which pole is colder south or north
social|user: my trip to goa photo post it on instagram
lists|user: please add list of things to buy for party
transport|user: how much is a train ticket to chicago
email|user: check to see if i have any new emails from my dad
weather|user: should i take my raincoat with me now
social|user: tweet complain at comcast
play|user: start a game and play with me
social|user: do i have any new friend requests
iot|user: i'd like some red lighting
iot|user: can you make the room brighter
email|user: does my company worker have a home phone number
play|user: let's play hits on the radio
cooking|user: thanksgiving turkey cooking procedure in five sentences is what
general|user: what time are the hockey games tonight
lists|user: erase all
audio|user: mute volume
social|user: did anyone like my photo i just posted
lists|user: read back my grocery list to me
calendar|user: remind me after ten minutes
email|user: how many phone numbers do i have for brenden
transport|user: train ticket
lists|user: what's on your list right now
iot|user: i'd like you to turn turn on the t. v.
datetime|user: what is eastern standard time right noe
social|user: please check the trending topics on twitter
audio|user: lower the speaker volume
cooking|user: how long do i cook maccoroni
play|user: hold
cooking|user: how long does it take to make vegetable lasagna
calendar|user: remove anniversary event from my calendar
audio|user: do not speak today
music|user: please rate current song as five stars
iot|user: olly put dark colors instead of light ones in the house
qa|user: tell me billy crytals address
calendar|user: do i have anything planned for the twenty first
calendar|user: hey send a meeting invite to mr. ross for this friday's meeting and block my calendar for friday afternoon
lists|user: remove cereal from my shopping list
calendar|user: can you give me the movie schedule
general|user: how about you
iot|user: make coffee at three
news|user: what's in the news
play|user: play kiss f. m. for me
social|user: tweet at
recommendation|user: what events are going in my town this week
audio|user: where is volume setting
general|user: tell me more about my events
cooking|user: show me recipes
general|user: what store is having sales tomorrow
qa|user: what size is a sperm whale
general|user: how are you feeling today
iot|user: how do i set my coffee machine to make coffee
transport|user: when does the f. train run today
play|user: start playing my most recent podcast
social|user: send a twitter complaint
iot|user: put on the vacuum on now and clean the living room
email|user: here is a new email address to be added to the contacts
qa|user: info on lisa ann please
iot|user: i want coffee everyday
social|user: post this to my facebook l. o. l.
takeaway|user: order pizza for delivery
calendar|user: i want a meeting till three o'clock
general|user: today i saw a bulldog
qa|user: where jackie chan currently live
general|user: what's shakin bacon
transport|user: call city cab to airport
lists|user: get rid of the list google
iot|user: show me the dim color
weather|user: weekly weather report
iot|user: turn my lights down to a lower level of brightness
cooking|user: give me a cooking tutorial
play|user: i want reggae
iot|user: turn off the lamps
email|user: do i have any new email
email|user: compose a new email to ray
lists|user: delete item from list
qa|user: two by two is
qa|user: what is the increase in stock value over the past week of disney
news|user: what are the top stories on c. n. n.
weather|user: will the weather be less than ten degree in paris
email|user: send a reply to mike with the answer four hundred and thirty from his email he sent this morning
iot|user: off all type of active devices
weather|user: what's the weather next wednesday
news|user: b. b. c. world headlines
qa|user: define elaborate
email|user: display recent email from john
email|user: do i have emails from this sender
calendar|user: can you delete the dentist appointment
iot|user: start the robot roomba
email|user: go to contacts and enter a new email address
transport|user: please book a ticket form jaipur to mumbai on tuesday
transport|user: take me to layfayette saint and canal
play|user: play my playlist starting from the bottom
calendar|user: what is the event agenda
social|user: get me a person a. s. a. p.
recommendation|user: kung fu panda three
music|user: title
play|user: let's play my most played song list
play|user: play netflix on my p. s. four
general|user: what causes osteoperosis
alarm|user: delete alarm
general|user: tell me what i wore yesterday
calendar|user: remove the appointment with george adams from my calendar
email|user: please check my gmail for new mail
lists|user: remind me of how many lists i have
email|user: check new email
play|user: my choice to play an audio from first
general|user: hey tell me more about my meetings today
general|user: when will the world end
calendar|user: please show today meeting with clients
news|user: will trump visit russia anytime soon
email|user: have i received any emails from jeffrey burnette
social|user: get me latest updates from facebook
music|user: is this song ed sheeran
datetime|user: what month is today
qa|user: who was the current prime minister of britain
qa|user: tell me the largest ocean in the world
calendar|user: i want you to make alert in the evening about upcoming meeting
general|user: olly i am taking day off tomorrow
qa|user: what is the exchange rate of euro and dollar
iot|user: enable smart socket
weather|user: display the seven day forecast for this week
play|user: play a game of contra as a second player
qa|user: divide seventy six in two parts
calendar|user: is this program is scheduled
datetime|user: time between us and canada
lists|user: please add sugar to my grocery list
email|user: did i email tom on the subject of gun control
play|user: let's play you'll be the keeper and never change position
weather|user: please give me todays forecast for new york city
play|user: please play only music of pop mix
calendar|user: set a notification for three two and one hours before next week's english final
social|user: post a new status on facebook saying that i am enjoying the nice weather
play|user: play songs by the band the beatles
iot|user: dim the lights in the living room
email|user: send an email to jake to tell him thank you
calendar|user: are there morning shows available
weather|user: what is the weather for this week
general|user: say a good joke for me right now
iot|user: make my usual
calendar|user: please remove remainder
weather|user: do i need a sweater today
email|user: please send a mail to my friend divya how are you
takeaway|user: i need to order some food from papa john's
email|user: send an email to my brother and say wedding anniversary
general|user: go on sweet talk me
qa|user: give the stock price details of motorolla
general|user: when is my friend's birthday coming up
email|user: can you write an email to chelsea
calendar|user: i have a function at washington tomorrow remind it
audio|user: raise the volume of the current music
calendar|user: are there any meetings set for next wednesday
lists|user: remove this list from the others
datetime|user: convert eight am manila time to new york time
weather|user: the sun is shinning bright will we have this weather for the rest of the day
play|user: play lady by kenny roger
email|user: do we have morgan's office's number
iot|user: olly change the lighting to blue
iot|user: hey olly chance the current light settings
general|user: what's a good joke
social|user: has anyone commented on my status
social|user: post hey everyone on facebook
play|user: play my most watched podcast
recommendation|user: info of the upcoming events
social|user: i had a problem with my burger can you tweet bk
alarm|user: alarm settings
iot|user: put dark colors instead of light ones in the house
cooking|user: is soft cheese better than hard
recommendation|user: give the list of theaters in the vicinity
play|user: play the song i listen to the most
alarm|user: set a new alarm for that time
email|user: hey siri start an email to coworker
iot|user: turn off all lights
email|user: i want to send an email to my family do you help me
email|user: which contact haven't i called in twelve months
alarm|user: please tell me what alarms are on
datetime|user: current time in japan
calendar|user: remove my next event
calendar|user: i am having a meeting on tomorrow set it
weather|user: how is the weather likely to be this week
calendar|user: i would need to be notified of church services on sundays at eleven am
calendar|user: what reminders do i have scheduled before noon tomorrow
play|user: play me in tic tac toe
email|user: i would like to reply to sarah's email
play|user: play britney spears live concert series
datetime|user: what is the time now in new york
email|user: respond to the email from john doe
qa|user: please find out the share price of microsoft in nasdaq
transport|user: tell me about the cheapest flight fares to nj today
calendar|user: how much mehta willing to invest in my company in meeting which held today at five hundred and twenty p. m.
qa|user: what is denzel washington's next movie
datetime|user: could you tell me the time in london
qa|user: what's the capital of kazakhstan
play|user: play a retro song in my playlist
play|user: lets hear the united states of anxiety podcast
play|user: open songs from major lazer
lists|user: delete my list
qa|user: how much is the us dollar worth in canada
music|user: who is the music director of this song
play|user: open audio book history of rome
general|user: are you aware this joke
social|user: tweet my current location
play|user: add podcast favorites to playlist and start
recommendation|user: where is the nearest walmart
play|user: play and shuffle all slow music songs
takeaway|user: take out available louies
email|user: alexa please send an email to mom
qa|user: where did amal clooney go to college
takeaway|user: i want two burgers and one coke order it fast
datetime|user: i'd like to know what time it is right now
play|user: lets play battleship
play|user: pandora
music|user: replay the musics
weather|user: what time should i go for a hike
calendar|user: tell me my schedule for later this afternoon
calendar|user: search my calendar for my next event and notify me before it occurs
email|user: respond to email
weather|user: i wish to know the weather in san fransico
email|user: send a replay email
general|user: who are your developers
transport|user: i need to go to dundee at five am on sunday by train
lists|user: android
play|user: please play the latest song from the album abbas
general|user: hey what has been happening interesting in sports lately
qa|user: what is an electronic emissions system
transport|user: check time of ten thousand eight hundred and eighty seven train from luni station on tuesday
transport|user: can you book a train ticket
qa|user: give me the description of a television circuit
cooking|user: boiling
play|user: resume harry potter book four
transport|user: can you please book train tickets for two for this friday
datetime|user: what is the current day month and year
play|user: play music playlist
play|user: can you play my favorite audio book of tarzan
alarm|user: is my alarm set for tomorrow morning
lists|user: add detergent to the list of things i need to buy
play|user: play football with me
alarm|user: review all alarms
play|user: olly i feel like dancing play me some rock north roll
qa|user: where was president madison born
transport|user: is there a connecting train from london to paris and what time
email|user: send reply
iot|user: discontinue use of lights
play|user: shadi special podcast play it
calendar|user: has my calendar been updated in the last ten minutes
qa|user: were the stocks rising or declining
play|user: play the most popular song by given artist
transport|user: can you book an uber tomorrow
calendar|user: remind me about
play|user: play all songs on shuffle
news|user: what's happening around the world
recommendation|user: show me painting exhibition in bay area
iot|user: switch off the master's bedroom
alarm|user: set my alarm for twelve p. m.
qa|user: stock price
recommendation|user: what is the highest rated movie now out
general|user: general health tips
qa|user: how much is the average house
iot|user: turn off my wemo socket
recommendation|user: what movies are out this week
play|user: video games
qa|user: please describe that object for me
play|user: can you put on love playlist
qa|user: please tell me what is the definition of cylinder
cooking|user: how is rice prepared
recommendation|user: show me reviews of my nearest location food court
play|user: open up and play music from my jogging playlist
cooking|user: show me a video on cooking fried chicken
music|user: current song playing what is it
audio|user: change volume level to maximum
calendar|user: is calendar event true
calendar|user: remind me the day before my car is due
play|user: start radio play
email|user: please check new email from andy
qa|user: when was the us got freedom
takeaway|user: i want to order chinese take-out
calendar|user: give me an update on the election in one hour
cooking|user: find the recipe for sambar in cookingforu application
play|user: play only my list
iot|user: clean the floor
news|user: latest news from the area
qa|user: what does oscillate mean
email|user: i need this email sent now
takeaway|user: call the nearest thai restaurant with delivery
calendar|user: remind me everyday at two p. m. for lunch
play|user: play next podcast
transport|user: directions to disney land
general|user: what is your name
datetime|user: is the time currently correct for where i am located
music|user: is the song by shakira
transport|user: schedule taxi pickup for monday at noon
news|user: what's the latest news from xinhua
qa|user: what is the factorial of ten
recommendation|user: tell me all events for today in my city
calendar|user: delete the shopping trip i have scheduled march twenty third
iot|user: activate the roomba
play|user: olly play poker with me
news|user: news articles on a particular subject
calendar|user: did i tell you to remind me something
general|user: can you make dinner for me
news|user: olly get me the popular news from b. b. c.
iot|user: turn off the lights in the bathroom
general|user: i want it to be able to tell me statistics about things it's done for me like how often i've eaten out this month
alarm|user: set alarm at six thirty am
lists|user: add toothpaste to my shopping list
lists|user: say the list
email|user: if it is from a very familiar place mark it as important
play|user: playback tom clancy splinter cell
general|user: hey i am having a bad day today what can i watch to cheer me up
social|user: let's tweet a complaint
social|user: lets send a tweet
qa|user: what is the capital of mexico
recommendation|user: do you have any suggestion action movies
email|user: please read my new mails
general|user: start a gossip
calendar|user: is this true about this date
lists|user: can you remove this item from the list
qa|user: explain the geographical location of india
recommendation|user: what's the next event at the library
play|user: nobody knows
qa|user: how big is the empire state building
weather|user: can i please have the weather for tomorrow here in costa mesa
calendar|user: set a reminder for this
weather|user: get todays climate forecast here
recommendation|user: give me the list of circus shows going on in the city right now
calendar|user: will you mark that i have a meeting with tom at three tomorrow
news|user: what do we have on new york time's front page
play|user: add this song for the next playing song
news|user: tell me international news
calendar|user: i need you to mark next monday
general|user: what features do you have planned to release in the future
social|user: two thumbs down at companyname
lists|user: get rid of tax list from nineteen ninety
cooking|user: do you know how to cook risotto
email|user: please check email contain job listing
calendar|user: how many people are attending my next meeting
play|user: play the last doctor who radio broadcast
lists|user: check recent to do list
play|user: could you please play the song of michael jackson
qa|user: iphone seven description
email|user: check any mail from amazon
lists|user: let me know the list
play|user: play my station
weather|user: shall i change my car tires to snow tires soon
lists|user: i need to make a list
general|user: technology
qa|user: what is the definition of forensic
social|user: can you contact samsung and say my washer is on fire
datetime|user: what day is the fifth
qa|user: where do most celebrities hang out
weather|user: does the weather call for rain saturday
iot|user: power off the wemo plug
news|user: is there any special in politic
qa|user: tell me about jaipur
qa|user: what is the definition of subjegant
cooking|user: please tell me how to i bake twelve oatmeal cookies
recommendation|user: any events this weekend in pondichery
play|user: hey google play some jazz music for me
news|user: what's the latest news on c. n. n.
email|user: what is the interview time from yesterday's email
play|user: please continue reading audiobook
weather|user: what's the temperature outside
play|user: play my favorite music now
qa|user: what is a neutral density filter and would i want a gradient one or a solid one also which would be better in style between the screw on one and the square ones
lists|user: begin a new list
general|user: google what are the basic things humans need
""".splitlines()]
