# Third-party notice

`gatett/tt_client.py` is a trimmed and modified version of **PyTeamTalk 0.2**
by Carter Temm (https://github.com/cartertemm/PyTeamTalk), used under the MIT
License. Changes: plain-socket transport instead of `telnetlib` (so it runs on
Python 3.13 and newer), a buffered line reader, thread-safe sending, and only
the parts GateTT needs are kept.

The country name table in `gatett/countries.py` was generated from
https://flagcdn.com/en/codes.json.

## MIT License

Copyright (c) Carter Temm

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
