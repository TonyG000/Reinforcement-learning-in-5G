---
source: "[[Meeting transcript 9 Oct 2026 - scheduler review.pdf]]"
pages: 11
type: transcript
date: 2026-10-09
tags: [context-thesis, scheduling, meeting, pcf]
---

# Meeting transcript — scheduler review and next steps for the PCF (week of 7 Oct 2026)

Original: ![[Meeting transcript 9 Oct 2026 - scheduler review.pdf]]

*Automatic transcription corrected by hand (Aly, Tony, Noura; about 47 min). The exact meeting date is not in the transcript; it is the weekly meeting after the 7 Oct queueing report. Page 1 is the summary and action items; pages 2–11 the transcript with time stamps. The plan written after this meeting is in [[Meeting 9 Oct 2026 — scheduler review and the plan after it]].*

## Page 1

```
Meeting Transcript
Participants: Aly, Tony, Noura | Length: about 47 minutes | Topic: packet scheduling pipeline results and
next steps for the PCF work



Summary
• The team (Aly, Tony and Noura) went through the packet scheduling pipeline experiments: token
  bucket, re-queuing, dispatch, inner rule and outer rule, each tested one stage at a time with the
  others fixed.
• Best token bucket: one per flow. Reordering inside a queue by deadline gave no useful results,
  since packets in a queue already arrive in order with the same delay budget.
• No single best configuration. Gaming up to 0.9 of the link: strict priority outer rule. Gaming above
  the link rate: weighted fair queuing with weights from the guaranteed rates. If one setting must
  serve all traffic: weighted fair queuing with guaranteed-rate weights, four queues per class, round
  robin dispatch per flow, oldest head of line as the inner rule, FIFO arrival order.
• Noura suggested running an RL agent over the whole pipeline configuration for a fixed traffic
  model and comparing it with the sweep results, and adding theoretical delay bounds to strengthen
  the paper.
• The PCF cannot change the queue configuration directly; it can change things like GBR, which
  then propagate. An intelligent data plane that adapts the pipeline could be compared against the
  intelligent PCF.
• Target for the NOMS paper: have it ready by the start of November (the deadline may be
  extended).


Action items from the discussion
• Rework the pipeline diagram so the scheduling stage contains the outer rule (picks the class) and
  the inner rule (picks the queue within the class).
• Add the baseline / default end-to-end configuration (one queue per class) to the report.
• Send the report and slides to Noura after the meeting.
• Check whether gaming protocols use in-band or out-of-band control, and whether 3GPP / IPv6
  support per-packet priority. This decides whether reordering inside a queue is worth keeping.
• Consider the processing and energy cost of a more complex pipeline, not only SLA and best-effort
  throughput.
• Run an RL agent over the full pipeline configuration for a fixed traffic model and compare with the
  sweep results.
• Work out theoretical delay bounds from input rate, queue size and drain rate.
• For next meeting: list what the PCF can change (GBR, allocation and retention priority, MBR, ...)
  and compare an intelligent PCF with an intelligent data plane.
• Have the NOMS paper ready by the start of November.
```

## Page 2

```
Transcript
Transcribed automatically and then corrected by hand using context. Speaker names were matched by voice
and context, so a few short interjections may be attributed to the wrong person. Words in square brackets are
unclear or added for context.


Setup and pipeline overview (0:27)
Tony 0:27 Yes, Professor, we can hear you now.

Noura 0:28 Okay, good.

Aly 0:30 All right, sounds good.

Aly 0:39 Okay, can you see the screen? It's coming. All right. Yeah, okay. So this week we thought
we'd go with a report rather than slides, because it's usually more detailed. The objective of this
week's work was to be done with the queuing stage and get back on track with the milestones of the
project and the PCF control. What we did is we tested every stage of the packet scheduling pipeline.
Our goal was to get the best configuration that we can carry forward into our later experiments. The
metrics were basically: first, having the SLA satisfied, and then, if the SLA is satisfied, we look at how
much best effort is being accommodated. This is the pipeline we're experimenting with. We have
multiple decision points, and we can try different things in every single stage. First of all, we have the
token bucket, and after the token bucket we have the queuing stage. Before the queues we have the
dispatch, and this rule can change based on how many queues we have; this will be clearer later.
Then we have the active re-queuing stage, where we change the order of the packets inside the
queue. Then there's the inner rule, which selects which queue of the class sends, and then the outer
rule. The way we did it is that we changed one stage at a time and kept the others fixed. That way
we're only testing the change in one of the configurations, and not testing multiple things at once. I
think it's important to define some terms before we get into our tests. So first of all...

Inner rule vs outer rule (2:58)
Noura 2:58 ...the inner rule and outer rule, these are basically the stages. So I thought a stage would
be something like "scheduling", which contains the inner and the outer rule. Okay, we can rework this,
but we can get there. However, I am surprised to see the inner rule before the outer rule.

Tony 3:29 Why is that, Professor?

Noura 3:33 You choose the class, and then you choose which queue of the class, right?

Tony 3:37 Oh, I get what you're saying now. The way we thought about it was that we start off with a
token bucket, and then after the dispatching we choose which queue from which class, and then the
outer rule would choose which class, out of the elected queue of each class. So I guess we
misunderstood that part.

Noura 4:07 We're talking about scheduling here, right? Not the queueing?

Tony 4:11 Yes. The queuing is just the order box, but the inner and outer rule are both the scheduling
part.

Noura 4:18 Because I see it more like... are all queues of the same class equally important? Maybe
not, right? So you decide first what class, and then you choose which queue within it.
```

## Page 3

```
Tony 4:34 That makes more sense. Yes. Okay, all right.

Test setup: sweeps, token bucket, re-queuing, dispatch (4:39)
Aly 4:39 Okay, so we had different sweeps. Just like we always do, we change the traffic intensity to
see which configuration is best when the network is more congested and which is best when it's less
congested. We also vary the traffic mix: sometimes most of the traffic is gaming flows, which have a
lot of SLA requirements, and sometimes we have traffic where best effort is the main flow, and so on.
These are the things we tried. I think it's better to go from the bottom up. For the token bucket, we did
some initial tests and decided, for simplicity, to use a two-color token bucket instead of three-color.
Then we tried different token buckets: the baseline with no token bucket at all, a token bucket per
flow, and another test with a token bucket per class. For the re-queuing part, we tried two different
things. The default is first in, first out, and the other is earliest deadline first. The deadline here comes
from the packet delay budget, so if something would exceed its packet delay budget, it can be brought
to the front of the queue. For the dispatch, we tried round robin or join the shortest queue, where
shortest can be defined by the number of packets or by the total size in bytes.

Discussion: ordering inside the queue and per-packet priority (6:22)
Aly 6:22 And then, so let...

Noura 6:23 Let me ask you something. The order inside the queue: first, first in first out, the second is
sorted by send time, delay budget. In case you have a queue per flow, you think there would
eventually be control packets with a harder delay budget, right? My question is, is this relevant to
queues that are per-flow? Can you imagine that you have different delay budgets, for example, within
the same flow? So I guess my question is, usually it's set to first in first out, right?

Tony 7:28 Yeah. If it's from the same flow, I don't think it...

Noura 7:32 There can be some reordering, of course. But if we're referring to one queue per flow, is it
always the case that the packet delay budget is the same?

Tony 7:41 I don't think so. So maybe the rescheduling would be useful even within the same flow.

Noura 7:52 Yeah, that's what I'm asking you. So you are open to that. For example, within the flow
there will be control packets that have a smaller delay budget, and you put those first. So it's like
priority, as a matter of fact. In 5G there is priority, so you can imagine packets being prioritized. So
this one, you can even add here: sorted by send time, delay budget, priority, or something like this.
Keep it open to whatever, you know?

Tony 8:38 Yeah, but wouldn't priority be the same for the same flow?

Noura 8:45 If it's per flow, yes. The 5QI is really on a per-flow basis, but I'm trying to remember if the
3GPP technical specification envisions per-packet priority. This is something we can investigate. But
regardless, I think it's good. If you consider IPv6, for example, I don't know if you're familiar with it, you
can put a priority per packet rather than just within the flow.

Tony 9:41 Okay, sounds good.
```

## Page 4

```
Outer rule and dispatch options (9:46)
Aly 9:46 And then lastly, for the outer rule, we tried basically strict priority and weighted fair queuing.
And then we tried different ways we can get the weights in weighted fair queuing. One thing we tried is
getting them from the 3GPP priority. Another is basing them on the delay budget, which is this row. Or
we can get them from the guaranteed rates: if something needs more, like the GBR is higher, then we
give it more weight.

Noura 10:22 Sorry, I'm still looking at the dispatch rule.

Tony 10:30 Yeah. So basically, if we have multiple queues per class, we need to think about which
packet is going to go into which queue. So we thought about a couple of different ways of dispatching
flows or packets into different queues: round robin, or join the shortest queue. In terms of shortest,
we're talking either about the number of packets or the size in bytes. And then per packet or per flow
for both of the previous algorithms.

Noura 11:16 And the per-packet or per-flow choice is applied to every...

Tony 11:23 We're trying to see if round robin per packet would be better or round robin per flow.
Round robin per flow is basically where you use round robin, but you assign the flow to a queue and
you don't change it. For the packet version, it's different for every packet, even if it's for the same flow.

Noura 11:52 Okay. So, queues per class, outer rule, strict priority...

Results: outer rule and best overall configuration (12:14)
Tony 12:14 For the results part, we're going to first talk about the outer rule, starting with strict priority.

Noura 12:22 Okay, go ahead. Oh, you mean for strict priority? And what is the load?

Tony 12:34 We're comparing it to the link capacity, so 0.8 of the 20 megabits per second.

Noura 12:40 Megabits per second.

Tony 12:41 So 0.8 would be 0.8 of that. Gaming misses 0% when it's at 0.8. However, at higher load
gaming misses more. With strict priority, it comes at the expense of best effort, and I think this graph
explains that more. In the first graph we can see the gaming packets missed, with the gaming load on
the x-axis. When the load increases, the gaming packets missed of course increase. Strict priority had
the fewest gaming packets lost, but it also had the fewest best-effort packets delivered, and we can
see that in the third graph. The setup we found most effective was four queues per class, using round
robin for the dispatch per flow, not per packet, and the inner rule we used was oldest head of line. This
table shows the different configurations we used: the gaming packets missed at 0.9 of 20 megabits
per second, and then the delay over here.

Tony 14:28 Should I continue, Professor?

Noura 14:29 Yeah. I think I'll take the time to read through it.

Tony 14:33 Yeah, sure thing. We can send it over after the meeting, definitely.

Token bucket results and the baseline configuration (14:39)
Aly 14:39 For the token bucket, the best configuration we found was having a token bucket per flow.
```

## Page 5

```
Noura 14:47 Sorry, how do you define "best configuration"? So you basically fix the others and you
change that one?

Aly 14:54 Yes, exactly.

Noura 14:57 What is the default configuration?

Aly 15:01 For every test we write first what's being set. For example, when we were testing which
outer rule was best, we wrote here that the inner rule is fixed at oldest head of line, and the
dispatching is round robin, and so on. So for every experiment we write what's being fixed, what the
baseline configuration is, basically.

Noura 15:27 Okay, I'm not sure about that. Can you tell me what the default is?

Aly 15:37 At the start, like the baseline.

Noura 15:40 Yes, I understand. There should be a default, an end-to-end default, and then you
change something in each experiment, right? So what would be the default end to end? I hope you're
not changing that, right?

Tony 15:53 No, no, we're not changing that. We had a baseline actually, but I just don't remember
what it was right now, and we don't have it in the report. I remember it was one queue per class.

Noura 16:05 Okay, please put it in the report.

Tony 16:06 Sure, sure, we'll do that.

Aly 16:14 These are the results of the token bucket. We also tried different configurations. We can't
look at all the combinations, but we looked at some of them. When testing the token bucket, we tested
the combinations of different token buckets with the different outer rules, to see whether a certain
combination is better than just changing one variable. The conclusion here is that the per-flow token
bucket was usually the best. It usually had the fewest packets missed, and the delay was also within
the packet delay budget.

Noura 16:59 So "missed"... it's...

Aly 17:10 In the beginning of the report we define "missed" as either the packet is lost or it violates the
SLA, so it arrives after the delay budget.

Noura 17:20 Ah, nice. Okay, that's good.

Re-queuing results and in-band vs out-of-band control (17:26)
Tony 17:26 For the ordering inside the queue, we found that reordering inside one queue by deadline
doesn't make any sense, because packets already arrive in order of their arrival time and they have
the same delay budget. So for the same class, it didn't give us useful results.

Noura 17:46 Yeah, I think this is what we can remove.

Tony 17:49 I guess we were just trying to get our hands more dirty with more configurations.

Noura 17:55 Yeah, I guess so.

Tony 17:57 So this is thus far just the different traffic mixes that we used.
```

## Page 6

```
Noura 18:03 I mean, having said that, we're talking about ordering inside the queue, right? Are you
having different priorities or delay budgets for packets within the same flow, or no? That's the thing I
asked you earlier. So unless you implement that, there's no point. But for gaming, it is something you
can actually investigate: is the control a different flow from the data, or is it the same flow? There are
multiple protocols out there where the control is in-band. That means there is only one connection,
and within that connection there are control packets and data packets. Some other protocols have
out-of-band control, like FTP. Out-of-band means that between the client and the server there are two
connections, two separate flows, one for control and one for data. You see my point? You can look at
the protocols out there for gaming and see whether they use out-of-band or in-band control. If they
use out-of-band control, then it's not worth reordering the queues. However, if they use in-band
control, then the control packets should eventually have higher priority. They can be marked at
different layers, maybe at the application layer. For example, if you are using RTP and RTCP on top
of UDP, the RTCP packets should definitely have higher priority than the RTP packets, because those
are basically control packets. So that is something you can investigate. If you find that there are
protocols that are in-band and where packets have different priority levels and different delay budgets,
then it's worth implementing. Otherwise...

Tony 20:40 It wouldn't be that useful, yes.

Recommended configurations by traffic type (20:41)
Tony 20:41 Okay, that sounds good. So we didn't find one recommended configuration, but we found
different best configurations for different traffic types. The first traffic type is voice and gaming well
below the link rate. In this case we don't really need to think about configurations, because it will be
guaranteed. But if gaming is up to 0.9 of the link, gaming is more throughput-hungry compared to
voice.

Noura 21:14 Okay, okay. Aly and Tony, I'm trying to understand here. In your experiments you fixed
everything and changed one thing. And here, the recommended configuration is you compile
everything together, so for every stage, this is what goes best with a particular traffic type. Is that it?

Tony 21:46 In terms of changing one thing, Professor, what I want to emphasize is that we tried all the
different configurations that we're referring to. So we tried weighted fair queuing with this number of
queues per class, and none in terms of the dispatch, and so on and so forth. So yes, we changed one
thing at a time.

Aly 22:10 We change one thing when we're comparing two different configurations, for example. If
we're comparing, let's say...

Tony 22:18 The graph where we were talking about the outer rules, strict priority and weighted fair
queuing, we're fixing everything else: four queues per class, assigned per flow, oldest head of line for
the inner rule, arrival order, which is the FIFO. But we also tried different combinations.

Noura 22:34 Okay, so you tried different combinations. That's a big number. So you did all those
experiments?

Aly 22:42 Well, we didn't try every combination, but we tried what would make sense.

Tony 22:47 We didn't try strict priority with the inner rule, for example, because there's no priority
within the same class. But yeah, we tried everything that made sense, I guess.
```

## Page 7

```
Noura 23:01 So what's the outcome?

Tony 23:03 Yeah, one second. Let me just go back. When gaming is up to 0.9 of the link, we found
that strict priority for the outer rule, four queues per class, and round robin for dispatching per flow, not
per packet, with oldest head of line for the inner rule, got the best results. For gaming above the link
rate, weighted fair queuing with weights from the guaranteed rates, which, as Aly said, got the best
result of the three weight types, again with four queues per class, round robin dispatching per flow,
and oldest head of line for the inner rule. If we were talking about one setting that must serve all the
traffic, I guess weighted fair queuing with weights from the guaranteed rates makes the most sense
for the outer rule, with four queues per class, round robin dispatching per flow, and oldest head of line
and arrival order, FIFO, for the inner rule.

Next steps: using the queues for the PCF (24:17)
Tony 24:17 So, this is in terms of the queue implementation. What we were thinking about after this
was how to make use of what we were building these couple of last weeks back into the milestones of
the internship we were working on in terms of the PCF and the actions. So, of course, the queues are
going to be very useful in terms of expanding our action space. So these were the actions we were
thinking about, like doing the guaranteed bitrate, changing the guaranteed bitrate through the outer
rule. Through weighted fair queueing weights, basically. These are obviously tentative things,
Professor. We wanted more of your input in terms of which actions we should really be working on
after implementing the queue part.

Traffic shape, adaptation and the cost of a complex pipeline (25:15)
[Noura reads through the slides; long pause]

Noura 26:20 Let's think carefully. Let's look at it this way. The shape of the traffic, right? The
distribution. How to say that... the distribution of flows.

Tony 27:04 Yeah, the number of flows in each class.

Noura 27:08 Yeah, the number of flows, and how many of these flows are gaming, how many are
video, how many are best effort, and so on. As this changes, you think the configuration would change
in order to meet the SLA efficiently. You can meet the SLA all the time, but if the shape of the traffic
changes, eventually you can change the configuration to allow more best effort to go through, or
something like this. Does it make sense, what I'm saying?

Tony 27:47 Yes, yes. The way we were thinking about it was that the first priority is the SLA, and once
you're done with that, you try to maximize best effort.

Noura 28:00 So there are two things you can take into consideration. First, yes, how much best effort
you can let through. You can also think about the cost of a complex pipeline. If you can do the job with
one queue, why would you use one queue per class?

Tony 28:26 Yeah, why increase the number of queues? It makes sense.

Noura 28:29 Yeah. If that allows you to save some energy or some processing time... because you
didn't account for that, right? The processing time.

Tony 28:41 Not really, no.
```

## Page 8

```
Noura 28:44 Okay. So initially, I'm trying to remember what it was. Was it more about the congestion,
or the configuration?

Tony 29:05 As a very big picture, Professor, we're trying to build an RL agent that can take actions for
the PCF: predict degradation and then act to prevent it.

Noura 29:19 Yeah, that's what I'm saying. It's more about degradation, but it can look at all the traffic
distribution, right? When the traffic distribution changes, it can maybe change the configuration to be
more efficient, more energy efficient, or just to let more best-effort traffic go through.

Noura 29:52 If we stick to the degradation... degradation doesn't happen only when there is
congestion, right? Even with the distribution: if you start with one configuration, and your traffic
distribution was this, and then there is a change in the traffic distribution, then eventually you can have
some degradation. Now, is degradation only looked at for GBR and delay-sensitive traffic, or can we
also consider how many best-effort flows are going through?

Noura 30:49 If we stick to [the simple case?], then for that degradation to be really visible, assuming
you start with a very good configuration, you might not notice it at all, right? So I'm trying to get a good
story, because we are at the stage where we are building the story, right?

Tony 31:15 Yes.

Noura 31:21 I want to show that it's not necessarily only because you are receiving more traffic. If you
are receiving more traffic, it's not very smart, I would say. It's very straightforward usually, right? But if
you show that the traffic shape has changed, if you look at the distribution of your packets, you would
see, for example, that once there is a peak in gaming, sometimes you would have more peak in voice
or best effort. Different shapes would eventually result in different configurations for your network to
be efficient too. So you need that adaptation. Initially we were looking at tweaking the peak rate of the
token bucket, or the size of the token bucket, and so on, but we can do better than that, obviously, by,
for example, starting a new queue and changing the dispatch, or changing the scheduler. So you have
all that configuration that can be adapted, can be changed.

Noura 33:03 So if you go to that table from earlier, the big table where you show me different...

Tony 33:29 No, that one. But the other one.

Noura 33:31 That's the bigger one. Yeah.

Noura 33:45 This one is really about programmability, right? Sorry, I'm speaking loud here. If you
show that you can play with these: the outer rule, the token bucket, non-per-flow and so on, order
inside the queue... this one doesn't make sense. [partly inaudible]

An RL agent for the whole pipeline (34:27)
Noura 34:27 So far, the results that you showed me earlier, you didn't do an RL agent for them, right?

Tony 34:41 No. Initially we didn't really understand whether we needed to build an RL agent for the
PCF. What we were thinking about, me and Aly two weeks ago, was that what we're doing right now,
the test bed and the simulation, adding the queues and the configurations, is going to be useful for the
actions of the RL agent on the PCF. But we didn't assume that we would need an RL agent at the
level of the queues.
```

## Page 9

```
Noura 35:17 No, but this can be done too, right? You came up with these results. You can also try
running an RL agent and see if it comes to the same conclusion.

Tony 35:36 In terms of the queuing configurations, Professor?

Noura 35:39 Like the whole pipeline configuration. Yeah, the whole thing. The agent will start
changing the configuration of every stage and come up with an end-to-end configuration for one
particular traffic model. Let's put it this way: you keep the same traffic model, the same traffic intensity
and the same distribution across the classes, best effort, voice, gaming. Sometimes it's more gaming
heavy, sometimes more voice heavy, sometimes more best effort. Then you look at the best
configuration that is output by the reinforcement learning agent.

Tony 36:51 In that case, are we trying to train an RL agent that, based on different traffic distributions
and intensities, switches the configuration? Or are we just trying to reach a conclusion about the best
configuration and then use that?

Noura 37:08 No, no, no. The idea is after that: you train the agent and let it go, and then you look at it
working. You change the traffic and see how it adapts the configuration. Of course, you would be
training it offline, and then you would test it with real traffic for a long period of time. So this is one
natural progression, I would say.

Tony 37:53 Progression, yes.

Noura 37:54 However, to make this stronger, I think we need formal or theoretical support for the
decision. For example, you showed me that if the traffic is like this, and this is how much gaming we
are sending within that traffic, this configuration is best. Can you prove that theoretically?

Tony 38:46 Could you please elaborate, Professor, on what you mean by theoretically?

Noura 38:51 Say, for example, this is how much traffic the queue is receiving, so the input rate. This is
the size of the queue, and this is the rate at which I'm draining the queue, like FIFO or something like
this. You can theoretically bound the delay within that queue, assuming you have a scheduler that
works in one particular way. That's quite easy, right? If you have an input rate and a draining rate for
the queue, you can bound the delay. If you are sending one packet per second and draining the
queue at half a packet per second, you can build the upper bound, at least of the delay. That's what
I'm trying to say. I think it would make things stronger, because otherwise it's very experimental.
Experimental is not bad, of course, but if someone can spend some time working on the theoretical
aspect of it...

Tony 40:44 Working on the theoretical aspect of it.

Noura 40:46 Yeah, that will strengthen the paper, you see.

Back to the PCF: what the focus is (40:50)
Tony 40:50 I just wanted to ask about that part, Professor. In that case, are we going to take more of a
trajectory towards the queuing for the paper, or are we still going to be focusing on the PCF and the
RL agent? Because I... no, I mean, we are doing...

Noura 41:08 No, no, no, we won't be doing an RL agent for that.

Tony 41:11 Yeah, for the PCF.
```

## Page 10

```
Noura 41:12 The focus is having an intelligent PCF, right?

Tony 41:17 Yes, yes.

Noura 41:18 Yeah. Now that I'm thinking about it... sorry. Back to the PCF: the PCF cannot change
the configuration of the...

Tony 41:38 Yes, exactly. That's what we were thinking about. We thought maybe it can change the
GBR, which would be reflected in the scheduling, for example. So it propagates, but it's not going to
work directly on the configurations, right?

Noura 41:55 Yeah, exactly. Okay, now I understand. So that would not be the job of the PCF. That
would be the data plane, more of an intelligent data plane.

Noura 42:23 Remind me what...

Aly 42:34 I think we can get it from the document, one second.

Tony 42:37 We had it in one of the presentations, I think. Professor, are you looking for the 3GPP one,
or the one that we have right now in the...

Noura 42:51 Yeah, something that we are still working with.

Tony 42:54 Okay.

Noura 42:56 And we can do some comparison too. We have an intelligent PCF that does this and that,
but we can do better if we also implement an intelligent data plane that adapts the pipeline to the type
of traffic. We can even do a comparison. That would actually be an excellent contribution. But let's get
back to the PCF, let's get back on track. What can the PCF change? You said the GBR.

Tony 43:40 I remember the allocation and retention priority was one of them. The MBR was one of
them. I'm just trying to remember off the top of my head.

Noura 43:51 We must have it somewhere, so we include that information. It should be handy.

[About a minute of silence while they look for the document]

Wrap-up, next steps and the NOMS deadline (44:52)
Noura 44:52 You're still looking for it, guys? That's fine. Let's leave it for next time, how about that?

Tony 45:02 Yeah, sure.

Noura 45:03 Okay, so for next time we need to discuss what the PCF can do. And maybe at the same
time we can start playing with a reinforcement learning agent that adapts that pipeline. We can fix the
configuration and see what we can do with the PCF, and then maybe compare the two agents and
see which one works better.

Tony 45:35 That's a good idea. Yes, definitely.

Tony 45:40 All right, sounds good, Professor. Just one last very quick question. I know we're shooting
for NOMS. When we searched, we found that there's a deadline in early December, correct me if I'm
wrong. November, sorry.

Noura 45:58 November, yes.
```

## Page 11

```
Tony 46:00 I believe, Professor, you're one of the judges, so I'm not sure if we can actually submit. We
just wanted to make sure, or are we submitting to a workshop later or something?

Noura 46:08 Either way. All right, so we should shoot for the end of November. Not the end, the start
of November, sorry. I think it might be extended. So let's try to have the paper ready by that deadline,
and then we can spend more time making it better. Okay?

Tony 46:30 Sure thing, Professor. Sounds good, thank you so much.

Noura 46:36 Thank you.

Aly 46:37 All right, see you. Have a good day. Bye-bye.
```
