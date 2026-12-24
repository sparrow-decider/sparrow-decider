## What it is

### Is this just a classifier? Why not train one?
Close. A trained classifier knows the labels it was trained on. Here you can change the question and the answers in each request, and start with no labelled examples.

If your question never changes and you have about 200 labelled examples or more, train a classifier. On our support desk test a word-count classifier did as well or better from 200 labelled messages on: 90.2% against 87.7% at 1,000. With 50 labels tuned nano was ahead, 65.2% against 57.3%. Those are role-played messages, not real customer mail. With no labels at all, [a free embedding lookup did better](/limits/#lookup) than nano on our two tests.

From version 0.5.0, `sparrow-decider eval FILE.csv` scores your own labelled rows and prints a word-count classifier beside Sparrow.

### So when is Sparrow the right choice?
The window is narrow. Use it when nothing bigger fits where the decision runs: a microcontroller, an offline device, or a program that may not use a network, a GPU or an account. Use it when you have few or no labelled examples and the answers change often, when you have less than a millisecond, or when you want the unsure cases passed on. If about 30 MB is fine and you have no labels, try an embedding lookup first. With about 200 labels or more, train a word-count classifier. [Both lists, with the numbers](/use-cases/#when).

### Why not the Strands Decider 2B?
Strands Decider is an open source project for larger decision models, which usually run on a GPU. We build on it and are not affiliated with it. Use its 2B model if you can run it. It is more accurate: on 18 subjects neither was trained for, it gets 0.86 and the small Sparrow models get 0.37 to 0.67. On the same requests an embedding lookup of about 30 MB, with no training, was right on 414 to 428 of 600, where nano was right on 300. It is a far larger model, usually run on a GPU behind a server. Sparrow nano is a 2.2 MB file that answers inside your own program in about half a millisecond on one server core. That is the trade.

### Why not use a small, cheap LLM?
For low volume, do. Consider Sparrow when the decision must happen on a device, inside your own systems, or with a probability you can set a cut-off on.

### Does it replace my LLM?
No. It takes the small decisions with a known list of answers. The LLM keeps the writing and the hard reasoning, and gets the cases Sparrow is unsure about.

### We already use Jev. Why look at this?
Jev is a hosted decision API from TypeSafe. It is the better choice if you need images, a hosted service that someone else runs, or a SOC 2 report.

Look at Sparrow if you want the decision inside your own program. It needs no account or key, you keep the model file, and the open source models are free. We have not compared the two on accuracy or speed. Test both on your own messages. [Already using Jev?](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/compare-jev.md) goes into more detail.

### What about OpenAI Decisions, Clef or Strands Decider?
Use one of them if a hosted API suits you. We have not tested any commercial one on the same hardware. Strands Decider is open source and we build on it. Our own work is the small models, the device runtime and a server that is in development.

## Accuracy

### How accurate is it?
It depends on the question. On 231 public JevBench tasks, sparrow-nano-general gets 122 right and the public 2B model gets 180. JevBench is a public set of test tasks for decision models, and that is our own local scoring, not a leaderboard score. On 18 subjects it never trained on, nano is right on 300 of 600 requests; an embedding lookup of about 30 MB is right on 414 to 428. The [benchmarks](/benchmarks/) show the tests it loses. Try it on your own examples before you rely on it.

### Can it make up an answer?
It picks from the options you give it, so it cannot return something outside your list. It can pick the wrong one.

### Can I trust the probability?
Treat it as a score to set a cut-off on. We have not shown that 0.9 means right nine times in ten. In one test on subjects it was not trained for, sparrow-nano-general gave 72 of 600 requests a probability of 0.9 or more and was right on 70 of those 72. With no cut-off it was right on 300 of 600. In another, at 0.70 it answered 178 of 544 and was right on 154 of those.

Confident wrong answers still happen. A cut-off reduces them and does not remove them. If you pass no cut-off, an answer under about 0.5 comes back with no value: [what to do then](/quickstart/#no-value).

### Which languages work?
The open source models are for English. Others have not been tested.

### Is it the fastest?
We do not claim that. We print measured comparisons with their conditions, including the ones we lose. If you have a like-for-like test, send it and we will run it and publish the result.

## Running it

### Does it need a GPU?
The open source models do not. The server in development does, because it runs larger models that handle more varied text, documents and images.

### Is there a cloud version?
No. We do not host anything. There is no Sparrow cloud, account or API key. When the server is released, you will run it on your own GPU, in your own cloud account or your own building.

### Does my data leave my machine?
With the open source package the model runs inside your own program, and the text you judge is not sent anywhere. The server in development is being built to run on your own GPU. We have not yet run the network test that would let us say more about it.

### Does it learn from my data by itself?
No. Loop, in development, is meant to collect corrections and test a new version, and to switch only when a named person approves. An early test did not meet the bar we had set.

### Can I train it on my own data?
Yes. From version 0.5.0, `sparrow-decider tune FILE.csv --out NAME` tunes the model on your own labelled rows, and `sparrow-decider eval FILE.csv` shows whether a word-count classifier does better on them. For sorting messages into teams there is also a web page: the [support desk](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) tunes the model on your corrections, on an ordinary computer. The scripts that trained the models are in the `training/` folder of the [repository](https://github.com/sparrow-decider/sparrow-decider). Fine-tuning the larger models is something we have done by hand; there is no tool for it that you can use yet.

### Can it approve or block what my agent does?
Do not use the small models for that. They are weak at that kind of judgement. Keep deny lists, spending limits and human approval in code.

## Licence, price and people

### Can I use it commercially?
The code is Apache-2.0. The model weights derive from MIT-licensed models, credited in the [NOTICE](https://github.com/sparrow-decider/sparrow-decider/blob/main/NOTICE) file. Read both before you ship.

### Is the server open source?
Its licence is not decided yet. Until it is, we have not given anyone a copy or permission to use it. Parts of it come from Strands Decider, which is Apache-2.0, and keep that licence. The small models, the Python package and the C runtime are open source today.

### Can I buy it?
No. Nothing is on sale and there is no price. What is likely to be paid later is help with running the server for a company: support, upgrades and controls for teams. See [what is open, and what will be paid](/pricing/).

### Who makes it, and who maintains it?
Vivek Raja, AWS AI Hero. One person. The [about page](/about/#maintenance) says how it is maintained, how to report a security problem, and what each release brought.

### Is it connected to Google, AWS or the Strands team?
No. It is an independent project that builds on open source work from others, credited on the [about page](/about/#credits).
