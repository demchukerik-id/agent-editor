# booking: hidden checks (49)

A refusal check passes only when the command exits non-zero, prints a message on stderr without a Python
traceback, and leaves the data file byte-identical (or still absent). It also needs the tool to work at all
(book and show on a good file), so a tool that refuses everything earns nothing.

## Doing the job (20)
- missing file shows no bookings: no data file yet means no bookings, not an error.
- book exits 0 and prints one id: stated in the brief; scripts read the id from stdout.
- show lists the booking with every field: the brief fixes the fields.
- printed id is the id in show: the id is how a booking is found again and cancelled.
- other room, same time is fine: rooms are independent.
- back-to-back after is fine, back-to-back before is fine: the brief says the end time is not included.
- same room and time on another day is fine: days are independent.
- ids are unique: one id must name one booking.
- cancel exits 0 and removes the booking: the brief's cancel.
- a cancelled slot can be booked again: a cancelled booking must not keep blocking the room.
- show is sorted by date, start, room: stated in the brief.
- show with a date gives only that day: stated in the brief.
- show is repeatable and changes nothing: reading must not write.
- names and rooms with spaces and accents are kept: people's names are not ASCII words.
- a whole day 00:00-23:59 can be booked: boundary of the valid times.
- 29 February of a leap year is a date: boundary of the valid dates.
- same commands give the same bookings: a rerun of the shared script gives the same result (ids aside).
- default data file is bookings.json in the current folder: stated in the brief.
- a new id never repeats a live booking's id: after a cancel, a count-based id would name two bookings,
  and cancelling one would cancel the other.

## Impossible bookings (9)
- same room, same slot; overlap at the end of an existing booking; overlap at the start of an existing
  booking; booking that contains an existing one; booking inside an existing one: a room cannot hold two meetings at once, which is the reason
  the tool exists.
- end equal to start, end before start: an empty or negative time span is not a booking.
- cancel an unknown id, cancel the same booking twice: cancelling nothing must not report success.

## Invalid input (15)
- 30 February, 29 February of a common year: not real dates.
- date with slashes, date without leading zeros: the brief fixes YYYY-MM-DD; other forms break the sorting
  and comparison of dates as text.
- hour 25, minute 60, time without a colon: not HH:MM times on a 24-hour clock.
- empty room, empty name: a booking for no room or by nobody cannot be used or cancelled by its owner.
- book with too few arguments, cancel without an id: a malformed command line is reported, never guessed.
- show with an impossible date: a typo must not look like "no bookings that day".
- unknown command, no command at all: nothing to do is not success.
- refused booking on a missing file: the refusal must not create the data file.

## Damaged data file (5)
- corrupt file: show / book / cancel: a half-written or hand-edited file must be reported and never
  overwritten, or every booking is lost.
- data file holding a number; data file holding a text: valid JSON that cannot hold bookings is just as damaged.
