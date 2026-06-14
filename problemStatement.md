# CP BINGO!

This project aims to be a web application that takes a user's codeforces username as input for 2 teams with multiple users for codeforces id and makes a bingo card for a contest. with problems initially of x rating and card size fixed and update card when someone submits the solution and final result also with timer and team score. 

# Features
- Takes a list of codeforces username as input for two teams
- Generates a bingo card with problems of x rating
- Each session with session id
- Updates the card when a user submits a solution
- New questions appear to conquer with rating x + 100
- Shows the final result with timer and team score
- End when bingo completes or timer ends
- All questions should be previously unattempted by user
- All questions should be from codeforces only

# Tech Stack
- Frontend: React
- Backend: FastAPI
- Database: SQLite
- API: Codeforces API

# Microservices
- Frontend service: Takes user input and displays the bingo card
- Backend service: Takes user input and generates the bingo card
- Codeforces service: Takes user input and generates the bingo card
- Update service: Updates the bingo card when a user submits a solution
- WebSocket service: Updates the bingo card when a user submits a solution
- Database service: Takes user input and generates the bingo card
- API service: Takes user input and generates the bingo card
- 




