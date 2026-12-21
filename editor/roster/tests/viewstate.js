d => JSON.stringify({ space: !d.getElementById('space').hidden, boxes: d.querySelectorAll('#space .box').length, scroll: d.documentElement.scrollHeight > d.documentElement.clientHeight })
