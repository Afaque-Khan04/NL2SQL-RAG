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

        rawData.textContent = JSON.stringify(data.results, null, 2);
    }
});
