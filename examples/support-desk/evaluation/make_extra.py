"""The author-written messages, kept here as plain text by topic, and the script that writes them to CSV.

  python make_extra.py      # writes ../extra-messages.csv (training) and extra-dev.csv (to choose settings)

Written by the Sparrow Decider authors with the help of an AI assistant on 2026-12-23. Apache-2.0. They are not customer messages.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
N = "No team"
B, S, R, U, A, W, G, O, P, Q = ("Billing disputes", "Shipping", "Returns", "Subscriptions", "Account details", "Website problems", "Sign-in", "Orders",
                                "Product questions", "Store questions")

TRAIN = {
    ("double_charge", B): """
I have been charged twice for the same order
My card shows two payments for order 5521 and I only placed it once
You took the money two times. Please return one of the payments.
There are two identical charges of 48.90 on my bank statement from your store
hi, i got billed double for my jacket
Duplicate charge on my account, please reverse it
Why was I charged twice? I pressed the button once.
The same amount left my account on Monday and again on Tuesday
I paid once but my bank shows it twice, can I get the second one back
double payment for order 90871, need a refund of the extra one
Looks like the payment went through twice when the page reloaded
I see 2 transactions for one pair of shoes!!
""",
    ("wrong_amount", B): """
I was charged 89 but the order total was 69
The amount on my card does not match my order
You charged me more than the price at checkout
My order was 35.00 and you took 53.00. Someone mixed up the numbers.
Why is the total on my statement higher than what I agreed to pay
You billed me full price even though the item was on sale
There is a charge from you that I do not recognise
I never bought anything from you but my card was charged 120
overcharged by 15 dollars on my last purchase, please fix
The discount was not taken off, I paid the wrong amount
Tax was added twice on my bill
""",
    ("invoice_or_receipt", B): """
I need an invoice with my company name for order 7781
The invoice you sent has the wrong amount on it
Can you send me the receipt again? I need it for my expenses
There is a mistake on my bill, the VAT number is missing
My accountant needs a copy of the invoice from October
I never got a receipt for my payment
The invoice shows two coats but I bought one
please resend invoice, cannot find it in my email
The billing address on the invoice is wrong
Could I have a proper tax receipt for last week's purchase
""",
    ("paid_but_no_order", B): """
The money was taken from my account but I have no order confirmation
I paid but there is no order in my account
Payment went through and then nothing, no order number, no email
My bank says you were paid 64.20 but your site shows no purchase
You have my money and I have no order
Charged for an order that does not exist in my history
checkout froze after I paid, money is gone and no order was made
I paid with my card yesterday and never received an order number
The payment is confirmed by my bank. Where is my order confirmation?
I was billed, but the order failed
""",
    ("money_back_no_return", B): """
I want my money back
Please refund me, I never received what I paid for and I do not want it any more
Give me a refund for order 3301
I cancelled in time and I still have not been paid back
You owe me a refund
How do I get my money back for a purchase I cancelled?
I would like a refund of the delivery fee, it came a week late
My money has not been returned after the cancellation
I demand a full refund of my payment
Can you refund the difference to my card
I asked for a refund last month and nothing has happened
Refund please, this charge was a mistake
""",
    ("gift_card_trouble", B): """
My gift card says it has no balance but I never used it
The gift card code is not accepted
I paid part with a gift card and it was taken twice
The voucher my sister gave me does not work
Gift card shows 0 after a failed order, can you put the money back
Your site refuses my store voucher
I typed the gift card number and it says already used
The coupon I got for my birthday was rejected
""",
    ("damaged_or_faulty", R): """
The lamp arrived broken
My jacket has a hole in the sleeve and it is brand new
The zip on the bag broke after two days
One of the glasses was smashed when I opened the box
The shoes are falling apart after a week, I want to send them back
The item is defective and will not switch on
There is a scratch across the front, I want a replacement
The seams came undone the first time I wore it
It came with a big dent in it. What can you do?
faulty product, how can I return it
""",
    ("wrong_item_or_exchange", R): """
You sent me the wrong item
I ordered a green shirt and got a blue one
This is not what I ordered, I got somebody else's trousers
Can I swap these for a size 42?
I would like to exchange the dress for a smaller one
The box had a completely different product in it
wrong product delivered, want the right one
Can I change this for another colour?
I got two left shoes
How do I exchange a present that does not fit?
""",
    ("part_missing_or_lost", S): """
One of the three items is missing from my parcel
The box came but the belt was not in it
Only half of my order arrived
I think my package is lost, it has been three weeks
The courier says it was handed over but nobody here has it
My delivery never came
Two shirts were in the parcel, I ordered four and the rest has not come
The parcel was left in the rain at the wrong house
Package stuck in the depot for ten days
where is the rest of my order
""",
    ("cancel_or_pause_subscription", U): """
I want to cancel my subscription
Please stop my membership from next month
Can I pause my subscription while I am away?
Do not renew my plan, I no longer need it
How do I end my membership?
cancel my subscription now please
I thought I had cancelled but the membership renewed
Put my membership on hold for two months
I do not want the yearly plan any more
Switch my subscription from yearly to monthly
""",
    ("close_account_or_stop_emails", A): """
Please delete my account and all my data
I want to close my account
Take me off your mailing list
Stop sending me marketing emails
How do I unsubscribe from the newsletter?
Remove my card from my account please
I get your adverts every day, please stop
Can you erase my personal information
I changed my email, please update my profile
Please change my phone number to the new one
""",
    ("site_or_app_error", W): """
The app crashes every time I open it
I get error 500 on the payment page
Your website is down
The page stays white after I log in
The checkout button does nothing
The app will not load my orders, it just spins
Pictures do not show on your site
It says something went wrong whenever I try to pay
Your site logs an error when I filter by size
The app freezes on the first screen since the update
""",
    ("locked_account", G): """
My account is locked
It says too many attempts and I cannot get in
I am locked out, please help
You blocked my login and I do not know why
My account was suspended after I typed the wrong password
I cannot sign in on my new laptop
The code to log in never comes
Someone else got into my account and changed the password
""",
    ("clear_other", O): """
Please cancel my order 2210, it has not been sent yet
Can I still add a hat to the order I made this morning?
Change my order from two shirts to three
I want to order by phone, is that possible
Please make my order express, I need it on Friday
What is this 4 dollar handling fee on my order?
""",
    ("clear_other", P): """
Is the black coat waterproof?
What is the rucksack made of?
Will the red dress come back in size 38?
Do the boots run small?
""",
    ("clear_other", Q): """
Are you open on New Year's Day?
Do you sell gift cards?
How long do I have to return something?
Do you give a student discount?
Do you have a shop in the city centre?
""",
    ("clear_other", S): """
How much is delivery to an island?
My parcel is late, when will it come?
I gave the wrong street for my delivery
""",
    ("clear_other", U): """
How much is the membership per year?
When does my subscription run out?
Can I pay my membership bill by bank transfer?
""",
    ("clear_other", R): """
You have had my returned coat for two weeks, when is the refund coming?
How do I send back a jumper that is too small?
""",
    ("clear_other", B): """
Another shop has the same jeans for 20 less, will you match it?
My promo code is refused
The price dropped the day after I bought it
I paid for something that turned out to be out of stock
""",
    ("thanks_or_praise", N): """
Thank you so much, all sorted now
Great service, thanks
Just wanted to say your team is lovely
Problem solved, no need to reply
I love the new coat, thank you!
Perfect, thanks for the quick answer
You were very helpful yesterday
Five stars from me
ok thanks
Happy holidays to everyone at the store
Received, thank you
Best shop ever, keep it up
""",
    ("spam_or_sales_pitch", N): """
We can put your website on the first page of search results, reply for a quote
Congratulations, you have won a prize, click the link to claim it
Cheap loans approved in five minutes
Dear sir, we are a manufacturer of plastic bags and offer the best price
Boost your followers today with our package
I came across your site and noticed some SEO issues, can we talk?
Earn 5000 a week from home
Invest in crypto now, guaranteed return
Our agency designs logos for shops like yours
Hot deals on printer ink for your office
Your mailbox is full, confirm your password at this link
Please find attached our catalogue of LED lights
""",
    ("wants_a_human", N): """
I want to speak to a person
Can someone call me please
Is there a real human there?
Stop sending me automatic replies, get me a manager
Please ring me back this afternoon
agent
I need to talk to somebody about my problem
Connect me to customer service
Give me your phone number so I can talk to someone
No bots please
Can I speak to your supervisor
let me chat with a live person
""",
    ("complaint_without_detail", N): """
This is the worst shop I have ever used
I am very disappointed
Terrible service, never again
Why does nobody answer my messages?
I have written three times and heard nothing
You people are useless
Still waiting for a reply
This is a joke
I am really unhappy with how I was treated
What a disaster from start to finish
Not good enough. Sort it out.
Nobody is helping me
""",
    ("jobs", N): """
Are you hiring at the moment?
I would like to apply for a job in your warehouse
Attached is my CV for the sales position
Do you offer internships for students?
Who do I contact about work in your store?
I had an interview last week and have not heard back
Any part-time jobs for the weekend?
What is the salary for the driver role?
""",
    ("press_partnership_wholesale", N): """
I am a journalist writing about online shops, who can I interview?
We would like to stock your products in our boutique
Do you do wholesale prices for resellers?
I have 40,000 followers and would love to work with you
Our charity is looking for sponsors for a run
Would you like to be a guest on our podcast?
We are interested in becoming a supplier
Can I use your photos in our magazine?
Looking for a partnership with your brand
School project: can we ask you some questions about your company?
""",
    ("off_topic_wrong_number", N): """
Is this the dentist?
What will the weather be tomorrow?
Hi Anna, are we still on for dinner tonight?
Sorry, wrong number
Can you help me with my maths homework
Tell me a joke
I would like to book a table for four
My flight was cancelled, what should I do
Who won the match last night?
Please bring milk when you come home
How do I fix my washing machine at home?
Can you recommend a good film?
""",
    ("legal_threat", N): """
You will hear from my lawyer
I am going to report you to the consumer authority
I am taking you to court
This is my final notice before legal action
My solicitor will contact you next week
I will report this company for fraud
Expect a letter from my attorney
I have filed a complaint against you with the ombudsman
""",
    ("unclear", N): """
hello
?
hi are you there
I have a question
help
Please see below
it does not work
asdf
test
same as before
yes
Can you check this for me
about my last message
Any news?
order
see attached
""",
}

# A second round, longer and more varied. Added because the first round was too small: on its own held-out folds no cut-off was safe.
MORE = {
    ("double_charge", B): """
Good morning, I bought a kettle on Friday and my credit card statement lists the payment two times. Could you look into it and send one of them back? Regards
charged me twice!!!! 34.50 and 34.50
My bank account was debited two times for order number 60017
I clicked pay, got an error, clicked again, and now both payments have gone through
There is a second charge for an order I made once
Hello, it seems I have paid double. One order, two payments. Please check.
twice billed for same thing
You charged my debit card again for something I already paid for
Can you explain why the same purchase shows up two times on my credit card?
The payment for my coat was taken yesterday and once more this morning
""",
    ("wrong_amount", B): """
Hi, the shirt was marked 25 but 32 was taken from my card. Why?
I do not know what this charge from your shop is for
There is a payment to you on my card and I have never shopped with you
My final bill is higher than the total I saw when I ordered
Your email said 110, my bank says 140. Which one is right?
Please correct the amount, you charged me for three and I bought two
A charge I did not authorise has appeared on my statement
You took too much money from me
I was meant to get 20 percent off and you charged the full amount
my card was charged for things I never bought
""",
    ("invoice_or_receipt", B): """
Hello, for my tax return I need the invoices for all my purchases this year
No invoice came with the parcel, could you email it to me?
invoice please, order 4410
I need a receipt in the name of my business
The total on the invoice is not what I paid
Can I download a receipt somewhere?
My invoice has the wrong date and the wrong name on it, please issue a new one
How can I get a copy of my bill
""",
    ("paid_but_no_order", B): """
I completed the payment last night but no order shows up and I have had no email from you
My card was charged and then the page said the order could not be placed
paid, no confirmation, no order. where did my money go
The order was declined but the money still left my bank
I have proof of payment but you say there is no order in my name
Did my order go through? I was charged but I received no confirmation
Payment taken, order missing
The site said payment failed but my bank shows it as paid
""",
    ("money_back_no_return", B): """
Hello, order 7702 was cancelled by you two weeks ago and I am still waiting for my money
I just want a refund
Can I be refunded for the item you could not deliver?
refund my payment please
How long does it take until a cancelled purchase is paid back to my card?
I have not received the refund you promised me
I am asking for my money back for the third time
You cancelled my purchase, so please return the payment
Give me back my 75 euros
Please send the money back to my bank account
""",
    ("gift_card_trouble", B): """
I tried to pay with the gift card from my aunt and it was refused at the till page
My gift card balance is wrong, there should be 30 left
The code on my gift card cannot be read
Gift voucher will not work, please help
I used half of my gift card and now the rest has disappeared
""",
    ("damaged_or_faulty", R): """
Hello, I opened the parcel today and the vase is in pieces. I would like a new one or my money back.
The heel came off the first time I wore these boots
Product damaged on arrival, see photo
The watch I bought last week has stopped
There was a stain and a tear in the dress when I unpacked it
My new kettle leaks
Poor quality, the handle snapped off, I want to return it
The screen is cracked, please replace it
these headphones only work on one side
The chair wobbles and one screw does not fit, I want to send it back
""",
    ("wrong_item_or_exchange", R): """
Hi, you sent me a small and I asked for a large. How do we swap it?
wrong item in the box, I ordered a lamp
There has been a mix-up, I received somebody else's order
I would like a different size, these trousers are too tight
Can the blue one be exchanged for a black one?
I received the wrong product, please send the right one
You sent the wrong colour
Is it possible to exchange an item without the original box?
I need one size up, can I swap?
not the jumper I ordered, this one is grey
""",
    ("part_missing_or_lost", S): """
Hello, my order had five things in it and only four were in the parcel. Can you send the missing one?
tracking says delivered. it is not here
The parcel never arrived
My package has disappeared, the tracking has not moved since the 3rd
missing item in my delivery
I waited all day and no parcel came
You forgot to put the socks in the box
My neighbour did not get it, the shop did not get it, so where is my parcel?
The delivery was left outside and somebody took it
Still no delivery after a month
""",
    ("cancel_or_pause_subscription", U): """
Hello, please end my membership at the end of this month and confirm it by email
I want to stop my subscription, it is too expensive
How can I cancel the auto renewal?
unsubscribe me from the monthly plan and stop taking the fee
My membership renewed by itself, I did not want that
Could I skip a month of my subscription?
Cancel membership
I want to quit the premium plan
Please freeze my membership until spring
I am not using my subscription any more, how do I end it?
""",
    ("close_account_or_stop_emails", A): """
Hello, please remove my account and delete everything you have stored about me
I no longer want an account in your store
how do i delete my profile
Please stop the promotional emails, I have asked before
unsubscribe
Too much advertising in my inbox, take me off the list
I want my personal data deleted
No more newsletters please
Update my address, I have moved house
I got married, please change my last name on the account
""",
    ("site_or_app_error", W): """
Hello, since this morning every page on your site shows an error, both on my phone and on my laptop
The app closes by itself when I tap on the basket
website not loading
The buy button is grey and cannot be clicked
Your page keeps freezing
I get a message that says page not found when I open my basket
The app is so slow that I give up every time
The menu on your site does not open on my tablet
There is a bug in the size filter
The site keeps going back to the first page when I pay
""",
    ("locked_account", G): """
Hello, my account has been blocked since yesterday and I cannot log in to see my orders
Please unlock my account
account locked!! help
I typed my password wrong a few times and now I am blocked
It will not accept my password any more
I never receive the text message with the login code
How do I get back into my account
My login does not work after I changed my phone
I forgot which username I used
I am sure the password is right but I cannot sign in
""",
    ("clear_other", O): """
I ordered this morning and want to take one item off, is it too late?
Please cancel the order I just placed, I chose the wrong model
I need two more of the same mug added to my order
There is an extra fee on my order that I did not expect
Can I upgrade to faster delivery for order 338?
How do I place an order for 30 items?
Swap the red scarf in my order for a green one before you send it
My order says 5 pieces, I meant to order 1
""",
    ("clear_other", P): """
How do I wash the wool jumper?
What are the measurements of the large bag?
Does this shirt shrink?
Is the sofa cover made of cotton?
Which size should I take if I am between M and L?
Do you still have the green boots in stock?
""",
    ("clear_other", Q): """
What are your opening hours?
When does the summer sale start?
What is your return policy?
What do I get as a gold member?
Can I buy a gift card in your shop?
Do your prices include tax?
""",
    ("clear_other", S): """
When will my order arrive?
Can you send my parcel to a different address?
Why is shipping so expensive?
What is the status of my delivery?
The delivery is five days late
""",
    ("clear_other", U): """
What does the subscription cost?
How much do I still owe on my membership?
I would like to extend my subscription for another year
When is my next membership payment due?
I want to pay the fee for my subscription
""",
    ("clear_other", R): """
I want to return these trousers, they are too long
Has my return arrived and when do I get the refund for it?
How do I print a return label?
Can I bring the shoes back to a shop?
""",
    ("clear_other", B): """
Why is this shirt cheaper on another site?
My discount code does not work
I bought a jacket and the day after it was 30 percent off
You sold me something that is not in stock
""",
    ("clear_other", A): """
Please add my new credit card and remove the old one
A service I never asked for was added to my account
My store credit is not showing
""",
    ("clear_other", W): """
The search gives no results for anything
My basket does not update when I remove something
My credit card is refused at the checkout
""",
    ("thanks_or_praise", N): """
Hello, I just wanted to say how happy I am with everything. Please thank the person who packed it so nicely.
thx!
Excellent, that is all I needed
You guys are great
The parcel came early and everything is perfect, thank you
My refund came through, many thanks
No further questions, have a nice day
Very pleased with my new boots
Thank you for sorting out my login so fast
I will tell all my friends about you
Super quick, love it
All good now, you can close this
""",
    ("spam_or_sales_pitch", N): """
Hello, I am a web designer and I would like to show you how your online store could sell more. Do you have ten minutes this week?
FREE VOUCHER!!! click here now
Your invoice is overdue, open the attached file to avoid closure
We supply cardboard boxes at the lowest price, minimum order 1,000
Do you need more customers? We can help with advertising
Lose weight fast with this one trick
You have inherited a large sum, please send your bank details
Special offer on cleaning services for your office
Our software can double your sales, book a demo
Dear owner, your domain name will expire, pay here
Meet singles near you
We offer translation services at a good price
Buy verified reviews for your products
""",
    ("wants_a_human", N): """
Hello, I do not want to explain this in writing. Please have someone call me tomorrow morning.
speak to human
Why can I not reach anyone by phone?
Is anybody there who can talk to me?
What number can I call?
Let me talk to the person in charge
I would like a call back
I don't want to talk to a computer
Transfer me to an employee please
customer service please
representative!!
Can one of your colleagues contact me?
""",
    ("complaint_without_detail", N): """
Hello, I have been a customer for years and I have never been treated like this. I am very upset.
Worst experience of my life
You should be ashamed
I am losing my patience
Why is this taking so long?
No reply for two weeks. Is this how you treat customers?
Very bad
I will never buy here again
Your colleague was rude to me
What kind of company is this
One star, and that is generous
I am so angry right now
nobody answers, nobody cares
""",
    ("jobs", N): """
Hello, I am a student and I am looking for a summer job. Do you need help in one of your shops?
Do you have open positions in customer service?
How can I send you my application?
I would love to work for you
Is the job in the warehouse still free?
Looking for an apprenticeship, do you take people?
When will I hear back about my application?
Do you need drivers?
Can my son do a work placement with you?
""",
    ("press_partnership_wholesale", N): """
Hello, I own three shops and would like to sell your bags. Who can I talk to about trade terms?
I write for a local paper and need a quote from your management
Do you work with influencers?
We make handmade candles and want to sell them through you
Would you donate a prize for our school raffle?
Bulk discount for companies?
I would like to propose a cooperation between our companies
Do you have an affiliate programme?
We are filming a documentary and would like to film in your store
I want to open a franchise
Who is responsible for purchasing at your company?
""",
    ("off_topic_wrong_number", N): """
Hello, is this the office of the vet? My dog needs an appointment.
When does the next bus leave?
who is this
Happy birthday grandma!
Can you send me a recipe for pancakes
What time is it in Tokyo?
I need a taxi to the airport
Did you see the news today?
My electricity has gone out, when will it be back?
Hey, are you coming to the party on Saturday?
I want to renew my passport
How tall is the highest mountain?
""",
    ("legal_threat", N): """
Hello, unless this is settled within seven days I will take legal steps against your company.
I will sue you
My lawyer has been informed
You are breaking the law and I will prove it
This will end in court
I will go to the police about this
I know my rights as a consumer
Consider this a formal complaint, legal proceedings will follow
""",
    ("unclear", N): """
hi
hello??
ok
no
I need help with something
Can someone help me
problem
Please fix
What about it?
can you look at that again
number 220
I sent you something, did you get it
this one
so?
as I said on the phone
why
...
still the same problem
how do I do this
It happened again
""",
}
for key, text in MORE.items():
    TRAIN[key] = TRAIN.get(key, "") + text

DEV = {
    ("double_charge", B): """
Bank app says the store took 72.00 from me two times on the same day
pls check, paid double for the kids boots
I bought one rug and paid for it twice, send one payment back
My credit card was hit twice for a single purchase
""",
    ("wrong_amount", B): """
The basket said 40 and my card was debited 58
Somebody used my card at your shop, that purchase is not mine
You put the wrong price through
""",
    ("invoice_or_receipt", B): """
My boss wants the invoice for the desk I bought
Bill has an error, it lists an item I did not take
Where can I get proof of payment for order 1920?
""",
    ("paid_but_no_order", B): """
Money gone, no order. What happened?
My payment was accepted but I cannot see any order and no mail came
Paid 30 minutes ago, still nothing confirms that I bought something
""",
    ("money_back_no_return", B): """
When will I see my money again? I cancelled the sofa on Sunday
I'd like to be refunded for this purchase
Pay me back what I paid
""",
    ("gift_card_trouble", B): """
I got a 50 gift card for Christmas and it will not go through
gift voucher rejected, says expired but it is new
""",
    ("damaged_or_faulty", R): """
The mirror was cracked in the box
Headphones stopped working after one day, can they go back?
The table has a broken leg
""",
    ("wrong_item_or_exchange", R): """
Got a hat instead of gloves
Could I trade the medium for a large
""",
    ("part_missing_or_lost", S): """
The charger was supposed to be in the parcel and it is not there
Nothing has turned up and the delivery date was ten days ago
The driver lost my package I think
""",
    ("cancel_or_pause_subscription", U): """
End my membership today
Is it possible to freeze the subscription over summer
""",
    ("close_account_or_stop_emails", A): """
I don't want an account with you any longer, remove it
Too many newsletters, make it stop
""",
    ("site_or_app_error", W): """
Blank screen when I open the shop on my phone
Every click gives me an error message
""",
    ("locked_account", G): """
Access blocked after three tries
can't get into my profile, says disabled
""",
    ("clear_other", O): """
Take the scarf off my order please, keep the rest
""",
    ("clear_other", P): """
Can the linen trousers be ironed?
""",
    ("clear_other", Q): """
What time do you close on Saturdays?
""",
    ("thanks_or_praise", N): """
Cheers, that fixed it
What a wonderful team you have
Got it, much appreciated
My daughter adores the present, well done
""",
    ("spam_or_sales_pitch", N): """
Get 10,000 visitors to your store for only 49
You have been selected for a free phone, confirm today
We sell packaging tape in bulk, shall I send prices?
Improve your Google ranking with our experts
""",
    ("wants_a_human", N): """
Pass me to an operator
I'd rather discuss this on the phone, call me
human please
""",
    ("complaint_without_detail", N): """
Shocking. Absolutely shocking.
I expected better from you
Fourth email. Is anybody reading these?
""",
    ("jobs", N): """
Do you have any vacancies?
I sent my application for the cashier post, is it still open
""",
    ("press_partnership_wholesale", N): """
I run a small shop and want to buy 200 units at trade price
Radio station here, could someone comment on Christmas shopping?
I make videos about fashion, want to collaborate?
""",
    ("off_topic_wrong_number", N): """
Is this the pizza place on Main Street?
What is the capital of Peru
Mum, call me when you land
""",
    ("legal_threat", N): """
See you in court
I am passing this to my legal team
""",
    ("unclear", N): """
??
hey
Can you do something about it
number 4417
the thing from last time
""",
}


def rows(groups):
    return [(line.strip(), team, topic) for (topic, team), text in groups.items() for line in text.splitlines() if line.strip()]


def write(path, groups):
    got = rows(groups)
    assert len({m.lower() for m, _, _ in got}) == len(got)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["message", "team", "topic", "source"])
        w.writerows((*r, "author-written") for r in got)
    return len(got), sum(t == N for _, t, _ in got)


if __name__ == "__main__":
    assert not {r[0].lower() for r in rows(TRAIN)} & {r[0].lower() for r in rows(DEV)}
    print("training", write(os.path.join(os.path.dirname(HERE), "extra-messages.csv"), TRAIN), "dev", write(os.path.join(HERE, "extra-dev.csv"), DEV))
