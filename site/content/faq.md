## What it is

### Is this just a classifier?
Close. A trained classifier knows the labels it was trained on. Here you can change the question and the answers in each request. If yours never change and you have labelled examples, train a classifier. It may be simpler and more accurate.

### Why not use a small, cheap LLM?
For low volume, do. Consider Sparrow when the decision must happen on a device, inside your own systems, or with a probability you can set a cut-off on.

### Does it replace my LLM?
No. It takes the small decisions with a known list of answers. The LLM keeps the writing and the hard reasoning, and gets the cases Sparrow is unsure about.

### We already use Jev. Why look at this?
Jev is a hosted decision API from TypeSafe. It is the better choice if you need images, a hosted service that someone else runs, or a SOC 2 report.

Look at Sparrow if you want the decision inside your own program. It needs no account or key, you keep the model file, and the open source models are free. We have not compared the two on accuracy or speed. Test both on your own messages. [Already using Jev?](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/compare-jev.md) goes into more detail.

### What about OpenAI Decisions, Clef or Strands Decider?
Use one of them if a hosted API suits you. We have not tested any commercial one on the same hardware. Strands Decider is open source and we build on it. Our own work is the small models, the device runtime and the server.

## Accuracy

### How accurate is it?
It depends on the question. On 231 public JevBench tasks, sparrow-nano-general gets 122 right and the public 2B model gets 180. That is our own local scoring, not a leaderboard score. The [benchmarks](/benchmarks/) show the tests it loses. Try it on your own examples before you rely on it.

### Can it make up an answer?
It picks from the options you give it, so it cannot return something outside your list. It can pick the wrong one.

### Can I trust the probability?
Treat it as a score to set a cut-off on. We have not shown that 0.9 means right nine times in ten. In one test on subjects it was not trained for, sparrow-nano-general gave 72 of 600 requests a probability of 0.9 or more and was right on 70 of those 72. With no cut-off it was right on 300 of 600.

### Which languages work?
The open source models are for English. Others have not been tested.

### Is it the fastest?
We do not claim that. We print measured comparisons with their conditions, including the ones we lose. If you have a like-for-like test, send it and we will run it and publish the result.

## Running it

### Does it need a GPU?
The open source models do not. The kit does, because it runs larger models that handle more varied text, and later images and audio.

### Does my data leave my machine?
With the open source package the model runs inside your own program, and the text you judge is not sent anywhere. The kit is being built to run in your own cloud account. We have not yet run the network test that would let us say more about the kit.

### Does it learn from my data by itself?
No. Sparrow Loop, in development, will collect corrections and test a new version, and it switches only when a named person approves.

### Can I train it on my own data?
For sorting messages into teams, yes: the [support desk](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) tunes the model on your corrections, on an ordinary computer. The scripts that trained the models are in the `training/` folder of the [repository](https://github.com/sparrow-decider/sparrow-decider). Tuning through the kit is in development.

### Can it approve or block what my agent does?
Do not use the small models for that. They are weak at that kind of judgement. Keep deny lists, spending limits and human approval in code.

## Licence, price and people

### Can I use it commercially?
The code is Apache-2.0. The model weights derive from MIT-licensed models, credited in the [NOTICE](https://github.com/sparrow-decider/sparrow-decider/blob/main/NOTICE) file. Read both before you ship.

### What does the kit cost, and when can I have it?
It is not on sale yet and has no published price.

### Who makes it?
Vivek Raja, AWS AI Hero. See the [about page](/about/).

### Is it connected to Google, AWS or the Strands team?
No. It is an independent project that builds on open source work from others, credited on the [about page](/about/#credits).
