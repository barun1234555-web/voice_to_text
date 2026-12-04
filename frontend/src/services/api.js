
const API_BASE = "/api";


async function request(endpoint, options = {}) {

    const response = await fetch(
        `${API_BASE}${endpoint}`,
        options
    );

    if (!response.ok) {

        const error = await response.json()
            .catch(() => ({}));

        const message =
            typeof error.detail === "string"
                ? error.detail
                : `Request failed: ${response.status}`;

        throw new Error(message);
    }

    return response.json();
}


// Check backend availability

export function checkHealth() {

    return request("/health");
}


// Upload local lecture

export function uploadLecture(file) {

    const formData = new FormData();

    formData.append("file", file);

    return request("/jobs", {

        method: "POST",

        body: formData
    });
}


// Submit YouTube lecture

export function submitYouTubeLecture(
    url,
    permissionConfirmed
) {

    return request("/jobs/youtube", {

        method: "POST",

        headers: {
            "Content-Type": "application/json"
        },

        body: JSON.stringify({

            url,

            permission_confirmed:
                permissionConfirmed
        })
    });
}


// Retrieve job status

export function getJobStatus(jobId) {

    return request(`/jobs/${jobId}`);
}


// Resume failed job

export function resumeJob(jobId) {

    return request(
        `/jobs/${jobId}/resume`,
        {
            method: "POST"
        }
    );
}


// Retrieve structured notes

export function getNotes(jobId) {

    return request(`/jobs/${jobId}/notes`);
}


// Retrieve English transcript

export function getTranscript(jobId) {

    return request(
        `/jobs/${jobId}/transcript`
    );
}


// PDF download URL

export function getPdfUrl(jobId) {

    return `${API_BASE}/jobs/${jobId}/download/pdf`;
}


// PowerPoint download URL

export function getPptUrl(jobId) {

    return `${API_BASE}/jobs/${jobId}/download/ppt`;
}
