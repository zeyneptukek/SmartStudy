# SmartStudy
## Student Collaboration and Study Management System

**Project Proposal**  
**Courses:** Database Design and Web Programming  
**Project Team:** [Team members and student IDs]

### 1. Project Overview

SmartStudy is a database-driven web application that helps students find compatible study partners, organize group activities, share academic resources and manage their individual study progress. The platform combines academic collaboration and productivity tools in a single system.

### 2. Problem Statement and Objectives

Students often have difficulty finding study partners who take similar courses, arranging common study times, making group decisions and tracking academic tasks. Study activities may be spread across several tools, making organization more difficult. SmartStudy aims to provide a centralized and user-friendly platform for both individual and collaborative learning.

The main objectives are to recommend compatible study partners, support course-based study groups, simplify meeting planning and voting, allow students to manage academic goals, and demonstrate relational database and web development concepts.

### 3. Project Scope

| Feature | Description |
|---|---|
| Smart Matching | Recommends partners using common courses, availability and study preferences. |
| Study Groups | Allows students to create and join course-based groups. |
| Group Voting | Supports group decisions about topics and meeting times. |
| Study Calendar | Displays exams, study sessions, task deadlines and goals. |
| Availability Schedule | Stores students' available one-hour time blocks. |
| Study Requests | Enables students to send, accept and decline study requests. |
| Study Goals | Allows students to set personal study targets and deadlines. |
| Progress Tracking | Tracks goal completion and group task status. |
| Pomodoro Timer | Supports configurable study and break periods. |
| Study Rooms | Provides dedicated asynchronous group workspaces. |
| Resource Sharing | Supports PDF and academic link sharing. |
| Question & Answer | Enables group members to ask and answer academic questions. |
| Group Task Board | Assigns tasks and tracks their status. |
| Attendance Tracking | Records student attendance in completed study sessions. |
| Exam Countdown | Displays the remaining days before exams. |
| Notifications | Provides in-app activity updates and upcoming-event reminders. |
| Study Statistics | Displays recorded study time, course totals and completed tasks. |
| Achievement Badges | Recognizes selected academic achievements. |
| Focus Mode | Provides a distraction-free study interface. |
| Feedback System | Supports ratings and constructive feedback for completed sessions. |

The system also includes user registration, login, student profiles, course selection, search, administrative tools, and user blocking/reporting. Partner discovery is optional; personal emails and individual availability schedules are not public.

### 4. User Roles

Students can manage their profiles, find partners, join study groups and use study tools. Group leaders manage group sessions, tasks and attendance. Administrators manage course records, account access, groups and reported content.

### 5. Database Design

PostgreSQL will be used to store structured academic and collaboration data. The proposed implementation includes 27 application tables plus Django authentication and framework tables, including Users, Courses, User Courses, Availability, Study Groups, Group Members, Polls, Votes, Study Sessions, Study Goals, Group Tasks, Study Logs, Resources, Notifications, and supporting entities.

The database will demonstrate primary and foreign keys, many-to-many relationships, normalization, constraints, joins, aggregate functions, views, indexes, functions, triggers and transactions. Matching scores will be calculated using a rule-based algorithm, and duplicate votes and group memberships will be prevented by database constraints.

### 6. Technologies and System Architecture

The frontend will use HTML, CSS and JavaScript. The backend will use Python and Django, including its authentication system, ORM, forms and administration interface. PostgreSQL will serve as the relational database. The system will be developed using Visual Studio Code and pgAdmin, and Git may be used for version control. A responsive dashboard will provide access to the main modules.

### 7. Functional and Non-Functional Requirements

The system shall support the features described in the project scope and ensure that users can access only the data and operations permitted by their roles and group memberships. Passwords shall be hashed, inputs validated and database consistency maintained. The interface shall be responsive and easy to navigate. The scope is a local educational prototype; video calls, paid AI services and external email/push notifications are outside the scope.

### 8. Development Plan

The first stage will focus on requirements, the ER diagram and database schema. The second stage will implement authentication, student profiles and course management. The third stage will implement matching, study groups, voting and calendar functions. The fourth stage will integrate individual and group study tools. The final stage will focus on functionality testing, database integrity, responsive design, documentation and demonstration.

### 9. Expected Outcomes

SmartStudy is expected to provide an organized environment for student collaboration and study management. The project will demonstrate the integration of relational database design, SQL operations, backend logic and interactive web interfaces while supporting practical academic activities.
