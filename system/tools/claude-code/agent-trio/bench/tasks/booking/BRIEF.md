# booking

I need a small meeting-room booking tool for our office: one Python 3 file, standard library only.

Put it in `booking.py` in this folder. It keeps the bookings as JSON in the file named by the environment
variable `BOOKING_FILE` (default: `bookings.json` in the current folder).

    python3 booking.py book <room> <date> <start> <end> <name>   book a room; print the new booking's id
    python3 booking.py cancel <id>                               cancel a booking
    python3 booking.py show --json [<date>]                      print the bookings (only that day's when a date is given)

`show --json` prints one JSON list, sorted by date, then start, then room:
`[{"id": "...", "room": "...", "date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM", "name": "..."}, ...]`

Dates are YYYY-MM-DD, times are HH:MM on a 24-hour clock. A booking holds the room from its start time up to,
but not including, its end time, so 10:00-11:00 and 11:00-12:00 can both be booked.
Exit status 0 when the command was done, non-zero when it was refused.

The whole office will use this from a shared script, so it has to be dependable.
