class DeepSearchApp {
    constructor() {
        this.apiBase = 'http://127.0.0.1:8000';
        this.isLoading = false;
        this.currentCitations = [];
        this.progressInterval = null;
        this.initializeEventListeners();
    }

    initializeEventListeners() {
        const searchBtn = document.getElementById('searchBtn');
        const queryInput = document.getElementById('queryInput');

        if (searchBtn && queryInput) {
            searchBtn.addEventListener('click', () => this.handleSearch());
            queryInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.handleSearch();
                }
            });
            queryInput.focus();
        } else {
            console.error('Search elements not found');
        }
    }

    async handleSearch() {
        const query = document.getElementById('queryInput').value.trim();
        const topK = parseInt(document.getElementById('topK').value) || 5;
        const useCache = document.getElementById('useCache').checked;

        if (!query) {
            this.showError('Please enter a question to search');
            return;
        }

        this.setLoading(true);
        this.hideError();
        this.hideResults();

        try {
            const response = await this.makeApiRequest(query, topK, useCache);
            this.displayResults(response);
        } catch (error) {
            console.error('Search error:', error);
            this.showError(error.message || 'Something went wrong. Please try again.');
        } finally {
            this.setLoading(false);
        }
    }

    async makeApiRequest(query, topK, useCache) {
        const response = await fetch(`${this.apiBase}/ask`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                query: query,
                top_k: topK,
                use_cache: useCache
            })
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || `API request failed with status ${response.status}`);
        }

        return await response.json();
    }

    displayResults(data) {
        if (!data) {
            this.showError('No data received from server');
            return;
        }

        this.displayAnswer(data.answer || '', data.citations || []);
        this.displayCitations(data.citations || []);
        this.displayMetadata(data.processing_time || 0, data.sources_used || 0);
        this.showResults();
    }

    displayAnswer(answer, citations) {
        const answerContent = document.getElementById('answerContent');
        if (!answerContent) return;

        let processedAnswer = answer || 'No answer generated.';
        
        // Replace citations with clickable spans
        if (citations && citations.length > 0) {
            citations.forEach(citation => {
                const citationPattern = new RegExp(`\\[${citation.id}\\]`, 'g');
                processedAnswer = processedAnswer.replace(
                    citationPattern, 
                    `<span class="citation" data-citation-id="${citation.id}" title="Click to view source ${citation.id}">[${citation.id}]</span>`
                );
            });
        }

        // Basic formatting
        processedAnswer = processedAnswer
            .replace(/\n/g, '<br>')
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>');

        answerContent.innerHTML = processedAnswer;
        answerContent.classList.add('fade-in');

        // Add click handlers for citations
        answerContent.querySelectorAll('.citation').forEach(element => {
            element.addEventListener('click', (e) => {
                const citationId = parseInt(e.target.dataset.citationId);
                this.highlightCitation(citationId);
                this.scrollToCitation(citationId);
            });
        });
    }

    displayCitations(citations) {
        const citationsList = document.getElementById('citationsList');
        const citationsCount = document.getElementById('citationsCount');

        if (!citationsList || !citationsCount) return;

        this.currentCitations = citations || [];

        citationsCount.textContent = this.currentCitations.length;

        if (this.currentCitations.length === 0) {
            citationsList.innerHTML = '<div class="citation-item"><div class="citation-text">No sources found for this query.</div></div>';
            return;
        }

        citationsList.innerHTML = this.currentCitations.map(citation => `
            <div class="citation-item" data-citation-id="${citation.id}">
                <div class="citation-header">
                    <div class="citation-id">${citation.id}</div>
                    <div class="citation-content">
                        <div class="citation-title">${this.escapeHtml(citation.title || 'Unknown Title')}</div>
                        <div class="citation-text">${this.escapeHtml(citation.content || 'No content available')}</div>
                    </div>
                </div>
                <div class="citation-meta">
                    <div class="confidence-badge">
                        ${((citation.confidence || 0) * 100).toFixed(1)}% relevant
                    </div>
                    <div class="citation-source">
                        <i class="fas fa-link"></i>
                        ${this.truncateUrl(citation.source)}
                    </div>
                </div>
            </div>
        `).join('');

        // Add click handlers for citation items
        citationsList.querySelectorAll('.citation-item').forEach(element => {
            element.addEventListener('click', () => {
                const citationId = parseInt(element.dataset.citationId);
                this.highlightCitation(citationId);
                this.scrollToCitation(citationId);
            });
        });
    }

    displayMetadata(processingTime, sourcesUsed) {
        const processingTimeEl = document.getElementById('processingTime');
        const sourcesCountEl = document.getElementById('sourcesCount');

        if (processingTimeEl) {
            processingTimeEl.innerHTML = `<i class="fas fa-clock"></i> Processed in ${processingTime}s`;
        }
        
        if (sourcesCountEl) {
            sourcesCountEl.innerHTML = `<i class="fas fa-database"></i> Used ${sourcesUsed} sources`;
        }
    }

    highlightCitation(citationId) {
        // Remove existing highlights
        document.querySelectorAll('.citation-item.highlighted').forEach(item => {
            item.classList.remove('highlighted');
        });
        document.querySelectorAll('.citation.highlighted').forEach(citation => {
            citation.classList.remove('highlighted');
        });

        // Add new highlights
        const citationElement = document.querySelector(`.citation-item[data-citation-id="${citationId}"]`);
        const answerCitation = document.querySelector(`.citation[data-citation-id="${citationId}"]`);

        if (citationElement) {
            citationElement.classList.add('highlighted');
        }

        if (answerCitation) {
            answerCitation.classList.add('highlighted');
        }
    }

    scrollToCitation(citationId) {
        const citationElement = document.querySelector(`.citation-item[data-citation-id="${citationId}"]`);
        if (citationElement) {
            citationElement.scrollIntoView({ 
                behavior: 'smooth', 
                block: 'center' 
            });
        }
    }

    truncateUrl(url, maxLength = 40) {
        if (!url || url === 'Unknown') return 'Unknown Source';
        if (url.length <= maxLength) return url;
        
        try {
            const urlObj = new URL(url);
            let displayUrl = urlObj.hostname + urlObj.pathname;
            if (displayUrl.length > maxLength) {
                displayUrl = displayUrl.substring(0, maxLength - 3) + '...';
            }
            return displayUrl;
        } catch {
            return url.substring(0, maxLength - 3) + '...';
        }
    }

    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    setLoading(loading) {
        this.isLoading = loading;
        const loadingElement = document.getElementById('loading');
        const searchBtn = document.getElementById('searchBtn');

        if (loading) {
            if (loadingElement) loadingElement.classList.remove('hidden');
            if (searchBtn) {
                searchBtn.disabled = true;
                searchBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Searching...';
            }
            this.animateProgressSteps();
        } else {
            if (loadingElement) loadingElement.classList.add('hidden');
            if (searchBtn) {
                searchBtn.disabled = false;
                searchBtn.innerHTML = '<i class="fas fa-search"></i> Search';
            }
            this.stopProgressAnimation();
        }
    }

    animateProgressSteps() {
        this.stopProgressAnimation();
        
        const steps = document.querySelectorAll('.progress-steps .step');
        if (steps.length === 0) return;

        let currentStep = 0;
        
        this.progressInterval = setInterval(() => {
            if (!this.isLoading) {
                this.stopProgressAnimation();
                return;
            }
            
            steps.forEach(step => step.classList.remove('active'));
            
            if (currentStep < steps.length) {
                steps[currentStep].classList.add('active');
                currentStep++;
            } else {
                currentStep = 0;
            }
        }, 800);
    }

    stopProgressAnimation() {
        if (this.progressInterval) {
            clearInterval(this.progressInterval);
            this.progressInterval = null;
        }
    }

    showResults() {
        const resultsElement = document.getElementById('results');
        if (resultsElement) {
            resultsElement.classList.remove('hidden');
            resultsElement.classList.add('fade-in');
        }
    }

    hideResults() {
        const resultsElement = document.getElementById('results');
        if (resultsElement) {
            resultsElement.classList.add('hidden');
        }
    }

    showError(message) {
        const errorElement = document.getElementById('error');
        const errorMessage = document.getElementById('errorMessage');
        
        if (errorElement && errorMessage) {
            errorMessage.innerHTML = `
                <h3>Oops! Something went wrong</h3>
                <p>${message}</p>
            `;
            errorElement.classList.remove('hidden');
        }
    }

    hideError() {
        const errorElement = document.getElementById('error');
        if (errorElement) {
            errorElement.classList.add('hidden');
        }
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    try {
        new DeepSearchApp();
        console.log('DeepSearch Nexus initialized successfully');
    } catch (error) {
        console.error('Failed to initialize DeepSearch Nexus:', error);
    }
});