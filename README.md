# Student Manager (MERN)

Add, view, search, filter, edit and delete student records.

## Requirements
- Node.js 20.19+ or 22.12+
- MongoDB running locally, or a MongoDB Atlas connection string

## Run

Terminal 1 (API):

    cd server
    npm install
    cp .env.example .env    # Windows: copy .env.example .env
    npm run dev

Terminal 2 (React):

    cd client
    npm install
    npm run dev

Open http://localhost:5173

## API

| Method | URL | Purpose |
|---|---|---|
| GET | /api/students?search=&course=&page=1&limit=10 | List students |
| GET | /api/students/:id | Get one student |
| POST | /api/students | Add a student |
| PUT | /api/students/:id | Update a student |
| DELETE | /api/students/:id | Delete a student |

## Test
With MongoDB running: `cd server && npm test`
(uses and then drops the `student_manager_test` database)

## Note
There is no login. Add authentication before putting this app online.
