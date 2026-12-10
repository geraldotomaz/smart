> The original scope document (2013), converted from PDF to Markdown and translated from Portuguese to English.
> The content was kept; only the formatting and a few typos were fixed.

# Scope - Intelligent Tutoring System (ITS)

## Overview

To provide a system that interacts with the user, to be used as a teaching tool. Its goal is to improve how
knowledge is passed on online, with an intuitive interface.

## Specifications

- Understand, through a survey, the main difficulties users run into.
- Provide a tool that represents knowledge intelligently, simulating human behavior, and that is easy to
  customize, giving users the impression that they are really interacting with a teaching agent.
- Work with the user's cognition, engaging them with the content at hand and encouraging learning.
- Make it easier for the content's knowledge to reach the user.
- Represent the content dynamically, not sequentially.

## Rationale and benefits

This system bridges the process of acquiring knowledge, where there are limits in how knowledge is passed on and
represented, since it is pre-established and static.

The Intelligent Tutor supports the teaching and learning process by providing a powerful tool that is easy to
understand.

The Intelligent Tutor's answers will come right away, whenever the student asks with a doubt, so the student
doesn't have to leave the study environment to search or to wait for feedback from others.

It can be customized and has no limits on knowledge. It works in any domain.

Being a dynamic system, it has the benefit of working through problem solving, looking for the best possible
solution and representing knowledge intelligently.

What sets this system apart is how it handles information and interacts with the student. The system changes
and can acquire knowledge on its own. These are techniques that represent knowledge by simulating human
intelligence, where what seems unreal becomes possible and viable with Neural Network and Fuzzy Logic
techniques.

## Goal

- Help users learn any subject by looking for content previously published on "certified", trustworthy
  websites, so that no incorrect information is passed on to the user.
- The system should initially be free, with more elaborate modules and more sophisticated options in a future
  paid version.
- Have its own database, to speed up the search for what the user asks.
- Serve more than one segment.
- Users will be able to register in the system to enjoy certain benefits, such as a progress report.
- Follow the user until their doubt is answered (if the answer is not in the base).
- Encourage the student to interact with the learning content dynamically.

## Problem statement

To improve the user's knowledge, this system becomes viable in the search for more precise information. First,
the system's intelligence must be defined, which is what sets this project apart. The system is grounded on
representing knowledge in a way the user can understand.

Representing knowledge through a proposed problem (a recurring doubt in the domain at hand) means the content is
better explored. We can therefore point out the crucial elements of this project, for research and development,
such as:

- Loose and inconsistent information
- Lack of interactivity with the content
- Loss of focus, from having to search several sources on the web.

## 1 - Research methodology

The complexity of this project demands thorough planning and well-defined goals, as well as a deeper description
of the needs that lead to building the system, so that its features meet what was defined.

In other words, for a theoretical and practical foundation, it is extremely important to understand the process
from the point of view of the actors involved in what works today.

Following that line of reasoning, qualitative and quantitative research will make the problems the system will
address more precise, given that we will have opinions and information that can be translated into numbers or
descriptions of the real world.

### 1.1 - What is an ITS

This project is grounded on the concept of an Intelligent Tutoring System (ITS). There are many definitions of
such systems. The one by WENGER, E. fits the proposed project best:

> "Intelligent Tutoring Systems are computer-based instructional systems with models of instructional content
> that specify 'what' to teach, and teaching strategies that specify 'how' to teach"

When defining an ITS we must take into account the need for the system's intelligence. For that, Artificial
Intelligence techniques and agent concepts are used.

According to Jonassen, an ITS must pass three tests before it can be considered intelligent:

1. The content of the topic or specialty must be encoded so that the system can access the information, make
   inferences or solve problems.
2. The system must be able to assess how the student acquires this knowledge.
3. The tutoring strategies must be designed to reduce the gap between the expert's knowledge and the student's.

### 1.2 - Basic architecture of an ITS

The main goal of ITSs is to meet each student's needs in a different way, with well-defined strategies and
models, giving the idea of interacting with a human teacher. The basic ITS architecture has four modules:

- **Student module** - stores models of the student's individual characteristics.
- **Tutor module** - has the knowledge about strategies and tactics, to select them according to the student's
  characteristics (represented in the student module).
- **Domain module** - holds the knowledge about the subject in the form of production rules, stereotypes, etc.
- **Interface module** - mediates the interaction between the tutor and the student.

![Basic architecture of an ITS](img/its-basic-architecture.png)

### 1.3 - Project architecture

This project covers the whole basic ITS architecture, proposing other features and improvements in how the
student acquires knowledge, and helping the tutor define the best way to pass knowledge on to the student
through interaction with teaching content.

Two databases and a set of pedagogical rules will be added to the basic architecture, providing the tutor module
with a solid base of teaching objects for the strategies and tactics it uses to decide on the best solution to
help a given student, or a group with the same difficulty.

The Domain module will get a knowledge base and a search engine that will use Google as an inexhaustible source
of information, bringing data into the database. This data will then be processed and categorized by a set of
rules.

The Student module will have a base of models, with relevant data about an individual student or a group. Besides
that data, this base will hold the student's history. From this data, the tutor module will know the best
strategy for a given problem.

![Project architecture](img/project-architecture.png)

### 1.4 - Project details

This section describes how the system will work and how the modules behave.

#### 1.4.1 - Interface module

It will handle all interaction with the student and the tutor, with just a dialog box to receive the information
the student types and to show the requested answer. That answer will be worked out in the tutor module.

#### 1.4.2 - Tutor module

The most complex module, it treats each student according to their problem. It exchanges information with all
the modules to show the best solution. After receiving the student's question, the tutor asks the student module
for the student's classification, to know where they fit, asks the domain for a search in the knowledge base and
returns the requested answer.

#### 1.4.3 - Domain module

- Student module
- Pedagogical rules
- Base of student models
- Knowledge base (cloud)

## Features

To begin with, there are 13 features that will be part of this system. They may be changed or added to, after an
evaluation. A short description of each feature follows:

- Search in an external base
- User x machine interaction chat
- Storage of the registered user's information
- User registration area
- Login area for registered users
- Filling the knowledge base
- Search in the internal base
- Answer formulation
- Satisfaction survey
- Error log

## Conclusion

For now, this project has an academic purpose, but in the future it may be used as an online education tool.

## Representation

There are tools with some characteristics similar to this system's. Known as a chatterbot, the ED robot is the
closest to our proposal.

For a better view of the idea, see the link below:

http://www.ed.conpet.gov.br/br/converse.php

## Bibliography

- Rezende, Solange Oliveira. *Sistemas Inteligentes: Fundamentos e Aplicações.*
- Gavidia, Jorge J.Z & Andrade, Leila C.V. *Sistemas Tutores Inteligentes*, final paper for the Artificial
  Intelligence course of the COPPE Systems graduate program at the Federal University of Rio de Janeiro.
- WENGER, E. *Artificial Intelligence and Tutoring Systems: Computational and Cognitive Approaches to the
  Communications of Knowledge.* Los Altos, CA: Morgan Kaufmann Publishers.
- JONASSEN, D.H., WANG, S., "The Physics Tutor: Integrating Hypertext and Expert Systems", *Journal of
  Educational Technology Systems*, Vol. 22(1), pp. 19-28, 1993.
