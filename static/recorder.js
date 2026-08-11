// MediaRecorder browser audio capture logic for Advanced RAG API

document.addEventListener('DOMContentLoaded', () => {
    const queryInput = document.getElementById('queryInput');
    const submitBtn = document.getElementById('submitBtn');
    const micBtn = document.getElementById('micBtn');
    const statusMsg = document.getElementById('statusMsg');
    const responseBox = document.getElementById('responseBox');
    const intentBadge = document.getElementById('intentBadge');
    const execTime = document.getElementById('execTime');
    const answerText = document.getElementById('answerText');
    const sqlContainer = document.getElementById('sqlContainer');
    const sqlCode = document.getElementById('sqlCode');
    const rawData = document.getElementById('rawData');

    let mediaRecorder = null;
    let audioChunks = [];
    let isRecording = false;

    // Handle Text Search Query
    submitBtn.addEventListener('click', async () => {
        const query = queryInput.value.trim();
        if (!query) return;

        statusMsg.textContent = 'Processing query...';
        responseBox.style.display = 'none';

        try {
            const res = await fetch('/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query })
            });

            if (!res.ok) {
                throw new Error(`Server returned status ${res.status}`);
            }

            const data = await res.json();
            displayResults(data);
            statusMsg.textContent = '';
        } catch (err) {
            statusMsg.textContent = `Error: ${err.message}`;
        }
    });

    // Handle Voice Recording
    micBtn.addEventListener('click', async () => {
        if (!isRecording) {
            startRecording();
        } else {
            stopRecording();
        }
    });

    async function startRecording() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];

            mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    audioChunks.push(event.data);
                }
            };

            mediaRecorder.onstop = async () => {
                const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
                statusMsg.textContent = 'Transcribing voice input...';

                const formData = new FormData();
                formData.append('file', audioBlob, 'speech.wav');

                try {
                    const res = await fetch('/transcribe', {
                        method: 'POST',
                        body: formData
                    });

                    if (!res.ok) throw new Error('Transcription failed');
                    const data = await res.json();
                    queryInput.value = data.text;
                    statusMsg.textContent = `Transcribed (${data.duration}s): "${data.text}"`;
                } catch (err) {
                    statusMsg.textContent = `Voice Error: ${err.message}`;
                }
            };

            mediaRecorder.start();
            isRecording = true;
            micBtn.classList.add('recording');
            statusMsg.textContent = 'Listening... Click mic again to stop.';
        } catch (err) {
            statusMsg.textContent = 'Microphone access denied or unsupported.';
        }
    }

    function stopRecording() {
        if (mediaRecorder && isRecording) {
            mediaRecorder.stop();
            isRecording = false;
            micBtn.classList.remove('recording');
        }
    }

    const viewModeSelect = document.getElementById('viewModeSelect');
    const tableContainer = document.getElementById('tableContainer');
    const jsonContainer = document.getElementById('jsonContainer');
    const tableHead = document.getElementById('tableHead');
    const tableBody = document.getElementById('tableBody');

    let currentResults = [];

    if (viewModeSelect) {
        viewModeSelect.addEventListener('change', () => {
            renderViewMode(viewModeSelect.value);
        });
    }

    function renderViewMode(mode) {
        if (mode === 'json') {
            tableContainer.style.display = 'none';
            jsonContainer.style.display = 'block';
        } else {
            jsonContainer.style.display = 'none';
            tableContainer.style.display = 'block';
        }
    }

    function renderTable(results, intent) {
        tableHead.innerHTML = '';
        tableBody.innerHTML = '';

        if (!results || results.length === 0) {
            tableBody.innerHTML = '<tr><td style="padding: 0.75rem; text-align: center; color: var(--text-muted);">No records retrieved</td></tr>';
            return;
        }

        // Prepare records list
        let rows = [];
        if (intent !== 'structured' && results[0] && results[0].document) {
            rows = results.map(item => {
                const row = { document: item.document, distance: item.distance ? Number(item.distance).toFixed(4) : 0 };
                if (item.metadata && typeof item.metadata === 'object') {
                    Object.assign(row, item.metadata);
                }
                return row;
            });
        } else {
            rows = results;
        }

        // Get headers
        const keys = Object.keys(rows[0] || {});
        
        // Render Table Header
        const trHead = document.createElement('tr');
        keys.forEach(key => {
            const th = document.createElement('th');
            th.style.padding = '0.75rem 1rem';
            th.style.textAlign = 'left';
            th.textContent = key;
            trHead.appendChild(th);
        });
        tableHead.appendChild(trHead);

        // Render Table Body
        rows.forEach(row => {
            const tr = document.createElement('tr');
            tr.style.borderBottom = '1px solid #1e293b';
            keys.forEach(key => {
                const td = document.createElement('td');
                td.style.padding = '0.75rem 1rem';
                const val = row[key];
                td.textContent = typeof val === 'object' ? JSON.stringify(val) : val;
                tr.appendChild(td);
            });
            tableBody.appendChild(tr);
        });
    }

    function displayResults(data) {
        responseBox.style.display = 'block';
        intentBadge.textContent = data.intent;
        intentBadge.className = `badge ${data.intent}`;
        execTime.textContent = `${data.execution_time_ms} ms`;
        answerText.textContent = data.answer;

        if (data.generated_sql) {
            sqlContainer.style.display = 'block';
            sqlCode.textContent = data.generated_sql;
        } else {
            sqlContainer.style.display = 'none';
        }

        currentResults = data.results || [];
        rawData.textContent = JSON.stringify(currentResults, null, 2);
        renderTable(currentResults, data.intent);
        renderViewMode(viewModeSelect ? viewModeSelect.value : 'table');
    }
});
