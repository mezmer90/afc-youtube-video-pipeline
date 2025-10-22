// Trends Page JavaScript

let currentScanId = null;
let currentResults = null;
let favorites = new Set();
let currentKeywords = [];

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadFavorites();
    loadSavedResults();
    loadFavoritesMain();  // Load standalone Favorites section
    loadFavoriteTopics();
    loadSavedDiscoverResults();  // Load last discovered topics
});

function quickScan(category, timeframe) {
    const keywords = [category];
    runScan(keywords, timeframe, 'medium', category);
}

function targetedScan(timeframe) {
    // NEW: Targeted scan using 'Things I Like' configuration
    document.getElementById('progressContainer').classList.add('active');
    document.getElementById('resultsContainer').style.display = 'none';
    updateProgress(0, 'Initializing Targeted Discovery...');

    fetch('/api/trends/scan', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            strategy: 'targeted',
            timeframe: timeframe
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            updateProgress(100, 'Analysis complete!');
            currentResults = data.result;
            displayResults(data.result);

            const videoCount = data.result.total_videos || 0;
            const aiSuffix = data.result.ai_analysis ? ' with AI insights' : '';
            showMessage(`Found ${videoCount} videos${aiSuffix} matching your interests!`, 'success');
        } else {
            showMessage(data.error || 'Scan failed', 'error');
        }
    })
    .catch(error => {
        showMessage(`Error: ${error.message}`, 'error');
    })
    .finally(() => {
        document.getElementById('progressContainer').classList.remove('active');
    });
}

async function openThingsILikeSettings() {
    console.log('[Settings] Opening Things I Like settings...');

    // Load current settings from backend
    try {
        const response = await fetch('/api/settings/things-i-like');
        console.log('[Settings] API response status:', response.status);

        const data = await response.json();
        console.log('[Settings] API response data:', data);

        if (data.success) {
            const config = data.config;
            console.log('[Settings] Config loaded:', config);

            // Load keywords
            currentKeywords = config.keywords || [];
            console.log('[Settings] Current keywords:', currentKeywords);
            renderKeywordList();

            // Load preferences
            document.getElementById('modalContentStyle').value = config.content_style || 'any';
            document.getElementById('modalAudienceLevel').value = config.audience_level || 'any';
            document.getElementById('modalNotes').value = config.notes || '';

            console.log('[Settings] Showing modal...');
            // Show modal
            document.getElementById('settingsModal').classList.add('active');
        } else {
            console.error('[Settings] API returned success=false:', data.error);
            // Still show the modal with empty defaults if API fails
            currentKeywords = [];
            renderKeywordList();
            document.getElementById('modalContentStyle').value = 'any';
            document.getElementById('modalAudienceLevel').value = 'any';
            document.getElementById('modalNotes').value = '';
            document.getElementById('settingsModal').classList.add('active');
            showMessage('Loaded with default settings. Configure your preferences below.', 'info');
        }
    } catch (error) {
        console.error('[Settings] Error loading settings:', error);
        // Still show the modal with empty defaults even if there's an error
        currentKeywords = [];
        renderKeywordList();
        document.getElementById('modalContentStyle').value = 'any';
        document.getElementById('modalAudienceLevel').value = 'any';
        document.getElementById('modalNotes').value = '';
        document.getElementById('settingsModal').classList.add('active');
        showMessage('Loaded with default settings. Configure your preferences below.', 'info');
    }
}

function closeSettingsModal() {
    document.getElementById('settingsModal').classList.remove('active');
}

function addKeyword() {
    const input = document.getElementById('newKeyword');
    const keyword = input.value.trim();

    if (keyword && !currentKeywords.includes(keyword)) {
        currentKeywords.push(keyword);
        renderKeywordList();
        input.value = '';
    }
}

function removeKeyword(keyword) {
    currentKeywords = currentKeywords.filter(k => k !== keyword);
    renderKeywordList();
}

function renderKeywordList() {
    const container = document.getElementById('keywordList');
    container.innerHTML = '';

    if (currentKeywords.length === 0) {
        container.innerHTML = '<div style="color: var(--text-muted); font-size: 13px; padding: 10px;">No keywords added yet. Add some topics above.</div>';
        return;
    }

    currentKeywords.forEach(keyword => {
        const tag = document.createElement('div');
        tag.className = 'keyword-tag';
        tag.innerHTML = `
            <span>${keyword}</span>
            <span class="remove" onclick="removeKeyword('${keyword.replace(/'/g, "\\'")}')">×</span>
        `;
        container.appendChild(tag);
    });
}

async function saveSettings() {
    const config = {
        keywords: currentKeywords,
        content_style: document.getElementById('modalContentStyle').value,
        audience_level: document.getElementById('modalAudienceLevel').value,
        notes: document.getElementById('modalNotes').value
    };

    try {
        const response = await fetch('/api/settings/things-i-like', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(config)
        });

        const data = await response.json();

        if (data.success) {
            showMessage('✓ Settings saved successfully!', 'success');
            closeSettingsModal();
        } else {
            showMessage('Failed to save settings: ' + (data.error || 'Unknown error'), 'error');
        }
    } catch (error) {
        showMessage('Error saving settings: ' + error.message, 'error');
    }
}

function pureDiscoveryScan(timeframe) {
    // Pure discovery: no keywords, just trending + AI analysis
    runScanHybrid([], timeframe, 'quick_wins', 0, true);
}

function runCustomScan() {
    const keywordsInput = document.getElementById('keywords').value.trim();
    const keywords = keywordsInput ? keywordsInput.split(',').map(k => k.trim()).filter(k => k) : [];
    const timeframe = document.getElementById('timeframe').value;
    const strategy = document.getElementById('strategy').value;

    if (strategy === 'hybrid') {
        // Hybrid strategy works with or without keywords
        // If no keywords: pure discovery mode (only mostPopular)
        // With keywords: hybrid discovery (mostPopular + keyword search)
        const focus = document.getElementById('focus').value;
        const maxKeywordSearch = parseInt(document.getElementById('maxKeywordSearch').value);
        const analyze = document.getElementById('analyzeAI').checked;

        runScanHybrid(keywords, timeframe, focus, maxKeywordSearch, analyze);
    } else {
        // Keyword-only strategy requires keywords
        if (!keywords || keywords.length === 0) {
            showMessage('Keyword-only strategy requires at least one keyword', 'error');
            return;
        }
        const filterMode = document.getElementById('filterMode').value;
        const category = document.getElementById('category').value.trim() || null;
        runScan(keywords, timeframe, filterMode, category);
    }
}

function toggleStrategyOptions() {
    const strategy = document.getElementById('strategy').value;
    const hybridOptions = document.getElementById('hybridOptions');
    const keywordOptions = document.getElementById('keywordOptions');

    if (strategy === 'hybrid') {
        hybridOptions.style.display = 'grid';
        keywordOptions.style.display = 'none';
    } else {
        hybridOptions.style.display = 'none';
        keywordOptions.style.display = 'grid';
    }
}

async function runSimpleScan() {
    const keyword = document.getElementById('keyword').value.trim();
    const timeframe = document.getElementById('timeframe').value;
    const maxVideos = parseInt(document.getElementById('maxVideos').value);

    if (!keyword) {
        showMessage('Please enter a keyword or phrase', 'error');
        return;
    }

    // Show progress
    document.getElementById('progressContainer').classList.add('active');
    document.getElementById('resultsContainer').style.display = 'none';
    updateProgress(10, 'Starting simplified scan...');

    try {
        updateProgress(30, `Searching for "${keyword}" videos...`);

        const response = await fetch('/api/trends/scan', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                keyword: keyword,
                timeframe: timeframe,
                max_videos: maxVideos
            })
        });

        const data = await response.json();

        if (data.success) {
            updateProgress(90, 'Claude AI filtering complete!');
            currentResults = data.result;
            displayResults(data.result);
            showMessage(`Found ${data.result.total_videos} videos! Claude AI analyzed and filtered the results.`, 'success');
        } else {
            showMessage(data.error || 'Scan failed', 'error');
        }

    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    } finally {
        updateProgress(100, 'Complete!');
        setTimeout(() => {
            document.getElementById('progressContainer').classList.remove('active');
        }, 1000);
    }
}

async function runScan(keywords, timeframe, filterMode, category) {
    // Show progress
    document.getElementById('progressContainer').classList.add('active');
    document.getElementById('resultsContainer').style.display = 'none';
    updateProgress(0, 'Initializing scan...');

    try {
        const response = await fetch('/api/trends/scan', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                strategy: 'keyword_only',
                keywords: keywords,
                timeframe: timeframe,
                filter_mode: filterMode,
                category: category
            })
        });

        const data = await response.json();

        if (data.success) {
            currentResults = data.result;
            displayResults(data.result);
            showMessage(`Found ${data.result.trending_videos_count} trending videos!`, 'success');
        } else {
            showMessage(data.error || 'Scan failed', 'error');
        }

    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    } finally {
        document.getElementById('progressContainer').classList.remove('active');
    }
}

async function runScanHybrid(keywords, timeframe, focus, maxKeywordSearch, analyze) {
    // Show progress
    document.getElementById('progressContainer').classList.add('active');
    document.getElementById('resultsContainer').style.display = 'none';

    const mode = keywords.length === 0 ? 'Pure Discovery Mode' : 'Hybrid Discovery Mode';
    updateProgress(0, `Initializing ${mode}...`);

    try {
        updateProgress(20, 'Fetching official trending videos from YouTube...');

        // Load user preferences for Claude AI filtering
        let userPreferences = null;
        try {
            const configResponse = await fetch('/api/settings/things-i-like');
            const configData = await configResponse.json();
            if (configData.success) {
                const config = configData.config;
                userPreferences = {
                    core_topics: (config.keywords || []).join(', '),
                    content_style: config.content_style || 'any',
                    audience_level: config.audience_level || 'any',
                    things_i_like_to_make: `I like creating content about: ${(config.keywords || []).join(', ')}. ${config.notes || ''}`
                };
            }
        } catch (error) {
            console.warn('Could not load user preferences for Claude:', error);
        }

        const response = await fetch('/api/trends/scan', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                strategy: 'hybrid',
                keywords: keywords.length > 0 ? keywords : ['tech', 'ai', 'productivity'], // Use broad defaults if empty
                timeframe: timeframe,
                focus: focus,
                max_keyword_search: keywords.length > 0 ? maxKeywordSearch : 0, // Skip keyword search if no keywords
                analyze: analyze,
                user_preferences: userPreferences  // NEW: Pass user preferences to Claude
            })
        });

        if (keywords.length > 0) {
            updateProgress(60, 'Keyword search complete...');
        } else {
            updateProgress(60, 'Trending videos fetched...');
        }

        const data = await response.json();

        if (data.success) {
            updateProgress(100, 'Analysis complete!');
            currentResults = data.result;
            displayResults(data.result);

            const videoCount = data.result.total_videos || 0;
            const aiSuffix = data.result.ai_analysis ? ' with AI insights' : '';
            const modeMsg = keywords.length === 0 ? ' (pure discovery - no keywords)' : '';
            showMessage(`Found ${videoCount} videos${aiSuffix}${modeMsg}!`, 'success');
        } else {
            showMessage(data.error || 'Scan failed', 'error');
        }

    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    } finally {
        document.getElementById('progressContainer').classList.remove('active');
    }
}

function updateProgress(percent, message, isError = false) {
    document.getElementById('progressBar').style.width = percent + '%';
    addLogEntry(message, isError ? 'error' : 'success');
}

function addLogEntry(message, className = '') {
    const logContainer = document.getElementById('progressLog');
    const entry = document.createElement('div');
    entry.className = `log-entry ${className}`;
    entry.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
    logContainer.appendChild(entry);
    logContainer.scrollTop = logContainer.scrollHeight;
}

function saveResults(result) {
    // Save results to localStorage for persistence
    try {
        localStorage.setItem('lastSearchResults', JSON.stringify(result));
        localStorage.setItem('lastSearchTimestamp', new Date().toISOString());
    } catch (error) {
        console.error('Failed to save results:', error);
    }
}

function loadSavedResults() {
    // Load saved results from localStorage on page load
    try {
        const savedResults = localStorage.getItem('lastSearchResults');
        const timestamp = localStorage.getItem('lastSearchTimestamp');

        if (savedResults) {
            currentResults = JSON.parse(savedResults);
            displayResults(currentResults);

            // Show when the search was performed
            const searchTime = timestamp ? new Date(timestamp).toLocaleString() : 'Unknown';
            showMessage(`Restored previous search results from ${searchTime}`, 'success');
        }
    } catch (error) {
        console.error('Failed to load saved results:', error);
    }
}

function clearResults() {
    // Clear results from display and localStorage
    if (confirm('Clear all search results? This will hide the results panel.')) {
        localStorage.removeItem('lastSearchResults');
        localStorage.removeItem('lastSearchTimestamp');
        currentResults = null;
        document.getElementById('resultsContainer').style.display = 'none';
        showMessage('Results cleared', 'success');
    }
}

function displayResults(result) {
    // Save results for persistence
    saveResults(result);

    // Update stats (handle both keyword_only and hybrid strategies)
    const totalVideos = result.total_videos || result.total_videos_found || 0;
    const trendingVideos = result.trending_videos_count || result.videos?.length || 0;

    document.getElementById('totalVideos').textContent = totalVideos;
    document.getElementById('trendingVideos').textContent = trendingVideos;
    document.getElementById('quotaUsed').textContent = result.quota_status?.used || result.quota_used || 0;

    // Display all videos
    displayVideos(result.videos, 'videoGrid');

    // Check if AI analysis is available
    const hasAI = result.ai_analysis && Object.keys(result.ai_analysis).length > 0;

    if (hasAI) {
        const analysis = result.ai_analysis;

        // Show AI tabs
        document.getElementById('quickwinsTabBtn').style.display = analysis.quick_wins?.length > 0 ? 'block' : 'none';
        document.getElementById('emergingTabBtn').style.display = analysis.emerging_topics?.length > 0 ? 'block' : 'none';
        document.getElementById('breakoutsTabBtn').style.display = analysis.breakouts?.length > 0 ? 'block' : 'none';
        document.getElementById('filteredTabBtn').style.display = analysis.filtered_out?.length > 0 ? 'block' : 'none';

        // Display Quick Wins
        if (analysis.quick_wins && analysis.quick_wins.length > 0) {
            const quickWinVideos = analysis.quick_wins.map(qw => qw.video_data || qw).filter(v => v);
            displayVideosWithCopyability(quickWinVideos, analysis.quick_wins, 'quickwinsGrid');
        }

        // Display Emerging Topics
        if (analysis.emerging_topics && analysis.emerging_topics.length > 0) {
            displayEmergingTopics(analysis.emerging_topics);
        }

        // Display Breakouts
        if (analysis.breakouts && analysis.breakouts.length > 0) {
            const breakoutVideos = analysis.breakouts.map(br => br.video_data || br).filter(v => v);
            displayVideos(breakoutVideos, 'breakoutsGrid');
        }

        // Display Filtered Out (Debug)
        if (analysis.filtered_out && analysis.filtered_out.length > 0) {
            displayFilteredVideos(analysis.filtered_out);
        }
    } else {
        // Hide AI tabs if no analysis
        document.getElementById('quickwinsTabBtn').style.display = 'none';
        document.getElementById('emergingTabBtn').style.display = 'none';
        document.getElementById('breakoutsTabBtn').style.display = 'none';
        document.getElementById('filteredTabBtn').style.display = 'none';

        // Display old-style trend topics if available
        if (result.trend_topics) {
            displayTrendTopics(result.trend_topics);
        }
    }

    // Show results container
    document.getElementById('resultsContainer').style.display = 'block';
}

function displayVideos(videos, containerId) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    if (!videos || videos.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">📭</div><p>No videos found</p></div>';
        return;
    }

    videos.forEach(video => {
        const card = createVideoCard(video);
        container.appendChild(card);
    });
}

function createVideoCard(video) {
    const card = document.createElement('div');
    card.className = 'video-card';

    const thumbnail = video.thumbnails?.high?.url || video.thumbnails?.medium?.url || '';
    const isFavorite = favorites.has(video.video_id);

    card.innerHTML = `
        <img src="${thumbnail}" alt="${video.title}" class="video-thumbnail">
        <div class="video-info">
            <div class="video-title">${video.title}</div>
            <div class="video-channel">${video.channel_title}</div>
            <div class="video-stats">
                <span>👁️ ${formatNumber(video.view_count)}</span>
                <span>👍 ${formatNumber(video.like_count)}</span>
                <span>💬 ${formatNumber(video.comment_count)}</span>
            </div>
            <div class="video-scores">
                <div class="score-badge ${getScoreClass(video.composite_score, 5)}">
                    Score: ${video.composite_score}
                </div>
                <div class="score-badge ${getScoreClass(video.engagement_rate * 100, 2)}">
                    Engagement: ${(video.engagement_rate * 100).toFixed(2)}%
                </div>
                <div class="score-badge">
                    Velocity: ${video.velocity_score}
                </div>
                <div class="score-badge">
                    ${video.hours_since_publish}h ago
                </div>
            </div>
            <div class="video-actions">
                <button class="action-btn" onclick="openVideo('${video.video_id}')">▶️ Watch</button>
                <button class="action-btn favorite ${isFavorite ? 'active' : ''}"
                        onclick="toggleFavorite('${video.video_id}', event)">
                    ${isFavorite ? '⭐' : '☆'} Favorite
                </button>
            </div>
        </div>
    `;

    return card;
}

function displayTrendTopics(topics) {
    const container = document.getElementById('trendTopics');
    container.innerHTML = '';

    if (!topics || topics.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">🔍</div><p>No trending topics detected</p></div>';
        return;
    }

    topics.forEach(topic => {
        const topicEl = document.createElement('div');
        topicEl.className = 'trend-topic';
        topicEl.innerHTML = `
            <div class="topic-header">
                <span class="topic-keyword">${topic.topic_keyword}</span>
                <span class="topic-stats">${topic.channel_count} channels • ${topic.video_count} videos</span>
            </div>
            <div class="topic-samples">
                ${topic.sample_videos.map(v => `<div>• ${v.title} (${v.channel})</div>`).join('')}
            </div>
        `;
        container.appendChild(topicEl);
    });
}

function displayVideosWithCopyability(videos, quickWinData, containerId) {
    const container = document.getElementById(containerId);
    container.innerHTML = '';

    if (!videos || videos.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">⚡</div><p>No quick wins found</p></div>';
        return;
    }

    videos.forEach((video, index) => {
        const qwData = quickWinData[index] || {};
        const card = createVideoCardWithCopyability(video, qwData);
        container.appendChild(card);
    });
}

function createVideoCardWithCopyability(video, qwData) {
    const card = document.createElement('div');
    card.className = 'video-card';

    const thumbnail = video.thumbnails?.high?.url || video.thumbnails?.medium?.url || '';
    const isFavorite = favorites.has(video.video_id);
    const copyScore = qwData.copyability_score || 0;

    card.innerHTML = `
        <img src="${thumbnail}" alt="${video.title}" class="video-thumbnail">
        <div class="video-info">
            <div class="video-title">${video.title}</div>
            <div class="video-channel">${video.channel_title}</div>
            <div class="video-stats">
                <span>👁️ ${formatNumber(video.view_count)}</span>
                <span>👍 ${formatNumber(video.like_count)}</span>
                <span>💬 ${formatNumber(video.comment_count)}</span>
            </div>
            <div class="video-scores">
                <div class="score-badge ${copyScore >= 8 ? 'high' : copyScore >= 6 ? 'medium' : ''}" style="grid-column: 1 / -1; font-weight: 600;">
                    🎯 Copyability: ${copyScore}/10
                </div>
                <div class="score-badge">
                    ${qwData.estimated_views || 'N/A'}
                </div>
                <div class="score-badge">
                    ⏱️ ${qwData.production_time || 'N/A'}
                </div>
            </div>
            ${qwData.why_easy ? `<div style="font-size: 11px; color: var(--text-secondary); margin-top: 8px; padding: 8px; background: #f0f8ff; border-radius: 4px;">💡 ${qwData.why_easy}</div>` : ''}
            <div class="video-actions" style="margin-top: 10px;">
                <button class="action-btn" onclick="openVideo('${video.video_id}')">▶️ Watch</button>
                <button class="action-btn favorite ${isFavorite ? 'active' : ''}"
                        onclick="toggleFavorite('${video.video_id}', event)">
                    ${isFavorite ? '⭐' : '☆'} Favorite
                </button>
            </div>
        </div>
    `;

    return card;
}

function displayEmergingTopics(topics) {
    const container = document.getElementById('emergingTopics');
    container.innerHTML = '';

    if (!topics || topics.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">🔥</div><p>No emerging topics found</p></div>';
        return;
    }

    topics.forEach(topic => {
        const topicEl = document.createElement('div');
        topicEl.className = 'trend-topic';
        topicEl.style.borderLeftColor = 'var(--error)';
        topicEl.innerHTML = `
            <div class="topic-header">
                <span class="topic-keyword">🔥 ${topic.topic}</span>
                <span class="topic-stats">${topic.channel_count} channels • ${topic.video_ids?.length || 0} videos</span>
            </div>
            ${topic.trending_signal ? `<div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 10px; padding: 8px; background: rgba(255, 170, 0, 0.1); border-radius: 4px;">📊 ${topic.trending_signal}</div>` : ''}
            ${topic.videos?.length > 0 ? `
                <div class="topic-samples">
                    ${topic.videos.slice(0, 3).map(v => `<div>• <strong>${v.title}</strong> (${v.channel_title})</div>`).join('')}
                </div>
            ` : ''}
        `;
        container.appendChild(topicEl);
    });
}

function displayFilteredVideos(filteredItems) {
    const container = document.getElementById('filteredGrid');
    container.innerHTML = '';

    if (!filteredItems || filteredItems.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">✅</div><p>No videos were filtered out - all videos passed the criteria!</p></div>';
        return;
    }

    filteredItems.forEach(item => {
        const video = item.video_data || {};
        const card = createFilteredVideoCard(video, item.reason || item.title || 'No reason provided');
        container.appendChild(card);
    });
}

function createFilteredVideoCard(video, reason) {
    const card = document.createElement('div');
    card.className = 'video-card';
    card.style.border = '2px solid #e74c3c';
    card.style.opacity = '0.85';

    const thumbnail = video.thumbnails?.high?.url || video.thumbnails?.medium?.url || '';

    card.innerHTML = `
        <img src="${thumbnail}" alt="${video.title || 'Unknown'}" class="video-thumbnail" style="filter: grayscale(50%);">
        <div class="video-info">
            <div class="video-title">${video.title || 'Unknown Title'}</div>
            <div class="video-channel">${video.channel_title || 'Unknown Channel'}</div>
            <div style="background: rgba(255, 51, 102, 0.1); padding: 10px; border-radius: 6px; margin: 10px 0; border-left: 3px solid var(--error);">
                <div style="font-size: 11px; font-weight: 600; color: #c0392b; margin-bottom: 4px;">❌ FILTERED OUT:</div>
                <div style="font-size: 12px; color: var(--text-secondary);">${reason}</div>
            </div>
            ${video.view_count ? `
            <div class="video-stats">
                <span>👁️ ${formatNumber(video.view_count)}</span>
                <span>👍 ${formatNumber(video.like_count || 0)}</span>
                <span>💬 ${formatNumber(video.comment_count || 0)}</span>
            </div>
            ` : ''}
            <div class="video-actions">
                <button class="action-btn" onclick="openVideo('${video.video_id}')">▶️ Watch</button>
            </div>
        </div>
    `;

    return card;
}

function toggleFavorite(videoId, event) {
    event.stopPropagation();

    const video = currentResults?.videos.find(v => v.video_id === videoId);
    if (!video) return;

    if (favorites.has(videoId)) {
        removeFavorite(videoId);
    } else {
        addFavorite(video);
    }
}

async function addFavorite(video) {
    try {
        const response = await fetch('/api/trends/favorites', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({action: 'add', video: video})
        });

        const data = await response.json();
        if (data.success) {
            favorites.add(video.video_id);
            loadFavorites();
            loadFavoritesMain();  // Update standalone Favorites section
            if (currentResults) displayVideos(currentResults.videos, 'videoGrid');
        }
    } catch (error) {
        console.error('Failed to add favorite:', error);
    }
}

async function removeFavorite(videoId) {
    try {
        const response = await fetch('/api/trends/favorites', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({action: 'remove', video_id: videoId})
        });

        const data = await response.json();
        if (data.success) {
            favorites.delete(videoId);
            loadFavorites();
            loadFavoritesMain();  // Update standalone Favorites section
            if (currentResults) displayVideos(currentResults.videos, 'videoGrid');
        }
    } catch (error) {
        console.error('Failed to remove favorite:', error);
    }
}

async function loadFavorites() {
    try {
        const response = await fetch('/api/trends/favorites');
        const data = await response.json();

        if (data.success) {
            favorites = new Set(data.favorites.map(v => v.video_id));
            displayFavoritesGrid(data.favorites);
        }
    } catch (error) {
        console.error('Failed to load favorites:', error);
    }
}

function displayFavoritesGrid(videos) {
    const container = document.getElementById('favoritesGrid');
    container.innerHTML = '';

    if (!videos || videos.length === 0) {
        container.innerHTML = '<div class="empty-state"><div class="empty-state-icon">⭐</div><p>No favorites yet. Click the star on videos to save them here!</p></div>';
        return;
    }

    videos.forEach(video => {
        const card = createFavoriteVideoCard(video);
        container.appendChild(card);
    });
}

function createFavoriteVideoCard(video) {
    const card = document.createElement('div');
    card.className = 'video-card';

    const thumbnail = video.thumbnails?.high?.url || video.thumbnails?.medium?.url || '';

    card.innerHTML = `
        <img src="${thumbnail}" alt="${video.title}" class="video-thumbnail">
        <div class="video-info">
            <div class="video-title">${video.title}</div>
            <div class="video-channel">${video.channel_title}</div>
            <div class="video-stats">
                <span>👁️ ${formatNumber(video.view_count)}</span>
                <span>👍 ${formatNumber(video.like_count)}</span>
                <span>💬 ${formatNumber(video.comment_count)}</span>
            </div>
            <div class="video-scores">
                <div class="score-badge ${getScoreClass(video.composite_score, 5)}">
                    Score: ${video.composite_score}
                </div>
                <div class="score-badge ${getScoreClass(video.engagement_rate * 100, 2)}">
                    Engagement: ${(video.engagement_rate * 100).toFixed(2)}%
                </div>
                <div class="score-badge">
                    Velocity: ${video.velocity_score}
                </div>
                <div class="score-badge">
                    ${video.hours_since_publish}h ago
                </div>
            </div>
            <div class="video-actions">
                <button class="action-btn" onclick="openVideo('${video.video_id}')">▶️ Watch</button>
                <button class="action-btn favorite active"
                        onclick="removeFavoriteFromGrid('${video.video_id}', event)"
                        style="background: var(--error); color: white; border-color: var(--error);">
                    🗑️ Remove
                </button>
            </div>
        </div>
    `;

    return card;
}

function removeFavoriteFromGrid(videoId, event) {
    event.stopPropagation();
    removeFavorite(videoId);
}

function switchFavoritesTab(tabName) {
    // Switch between topics and videos in the Favorites section
    const tabs = document.querySelectorAll('#favoriteTopicsTab, #favoriteVideosTab');
    const buttons = document.querySelectorAll('[onclick^="switchFavoritesTab"]');

    tabs.forEach(tab => tab.classList.remove('active'));
    buttons.forEach(btn => btn.classList.remove('active'));

    if (tabName === 'topics') {
        document.getElementById('favoriteTopicsTab').classList.add('active');
        buttons[0].classList.add('active');
    } else if (tabName === 'videos') {
        document.getElementById('favoriteVideosTab').classList.add('active');
        buttons[1].classList.add('active');
    }
}

async function loadFavoritesMain() {
    // Load both favorite topics and favorite videos
    await loadFavoriteTopics();
    await loadFavoriteVideos();
    updateFavoritesCount();
}

async function loadFavoriteVideos() {
    try {
        const response = await fetch('/api/trends/favorites');
        const data = await response.json();

        if (data.success) {
            displayFavoritesGridMain(data.favorites);
        }
    } catch (error) {
        console.error('Error loading favorites:', error);
    }
}

async function updateFavoritesCount() {
    // Update the favorites count badge in the header
    try {
        const [topicsResponse, videosResponse] = await Promise.all([
            fetch('/api/trends/favorite-topics'),
            fetch('/api/trends/favorites')
        ]);

        const topicsData = await topicsResponse.json();
        const videosData = await videosResponse.json();

        const topicsCount = (topicsData.success && topicsData.topics) ? topicsData.topics.length : 0;
        const videosCount = (videosData.success && videosData.favorites) ? videosData.favorites.length : 0;
        const totalCount = topicsCount + videosCount;

        const countElement = document.getElementById('favoritesCount');
        if (countElement) {
            if (totalCount > 0) {
                countElement.textContent = `(${topicsCount} topics, ${videosCount} videos)`;
            } else {
                countElement.textContent = '';
            }
        }
    } catch (error) {
        console.error('Error updating favorites count:', error);
    }
}

function displayFavoritesGridMain(videos) {
    const grid = document.getElementById('favoritesGridMain');

    if (!videos || videos.length === 0) {
        grid.innerHTML = `<div style="text-align: center; padding: 40px; color: var(--text-muted);">
            <p>No favorite videos yet!</p>
            <p style="font-size: 14px;">Save videos from search results to see them here.</p>
        </div>`;
        return;
    }

    grid.innerHTML = videos.map(video => createVideoCard(video).outerHTML).join('');
}

function switchTab(tabName, event) {
    // Update tab buttons
    document.querySelectorAll('.tab').forEach(tab => tab.classList.remove('active'));

    // If event is provided (clicked from tab button), highlight that button
    if (event && event.target) {
        event.target.classList.add('active');
    } else {
        // If no event (called programmatically), find and activate the tab button
        const tabButton = document.querySelector(`.tab[onclick*="'${tabName}'"]`);
        if (tabButton) tabButton.classList.add('active');
    }

    // Update tab content
    document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
    document.getElementById(tabName + 'Tab').classList.add('active');
}

function openVideo(videoId) {
    window.open(`https://www.youtube.com/watch?v=${videoId}`, '_blank');
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num;
}

function getScoreClass(value, threshold) {
    if (value >= threshold) return 'high';
    if (value >= threshold * 0.5) return 'medium';
    return '';
}

function showMessage(text, type) {
    const container = document.getElementById('messageContainer');
    container.innerHTML = `<div class="message ${type}">${text}</div>`;
    setTimeout(() => {
        container.innerHTML = '';
    }, 5000);
}

function cancelScan() {
    // TODO: Implement cancel logic
    document.getElementById('progressContainer').classList.remove('active');
}

async function discoverTrendingTopics() {
    const btn = document.getElementById('discoverBtn');
    const loading = document.getElementById('discoverLoading');
    const container = document.getElementById('trendingTopicsContainer');
    const list = document.getElementById('trendingTopicsList');

    try {
        btn.disabled = true;
        loading.style.display = 'inline';
        container.style.display = 'none';

        // Show detailed loading progress
        loading.innerHTML = `
            <div style="display: inline-block; margin-left: 15px; color: var(--accent-cyan); font-weight: 500;">
                <span class="spinner"></span>
                <span id="progressText">Discovering trending YouTube topics...</span>
            </div>
        `;

        // Simulate progress updates (since we can't stream from backend easily)
        const progressInterval = setInterval(() => {
            const messages = [
                'Searching for AI news and launches...',
                'Checking Google/Meta Ads updates...',
                'Finding new AI tools...',
                'Discovering ChatGPT features...',
                'Looking for automation tips...',
                'Searching productivity tools...',
                'Finding SaaS deals...',
                'Checking prompt engineering news...',
                'Discovering business AI tools...',
                'Finding breaking tech news...',
                'Processing results...'
            ];
            const progressText = document.getElementById('progressText');
            if (progressText) {
                const randomMsg = messages[Math.floor(Math.random() * messages.length)];
                progressText.textContent = randomMsg;
            }
        }, 3000);

        const response = await fetch('/api/trends/discover-topics', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                use_things_i_like: true
            })
        });

        clearInterval(progressInterval);

        const data = await response.json();

        if (!data.success) {
            showMessage(data.error || 'Failed to discover topics', 'error');
            return;
        }

        // Display filtering stats
        const filteringStats = `
            <div style="background: var(--bg-tertiary); padding: 15px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; color: var(--text-primary);">
                <strong>🔍 Discovery Results:</strong><br>
                ✓ Searches completed: ${data.successful_searches}/${data.total_searches}<br>
                ✓ Total topics found: ${data.total_topics_found}<br>
                ✓ Duplicates removed: ${data.duplicates_removed}<br>
                ✓ Unique topics: ${data.unique_topics}<br>
                📅 Search date: ${data.search_date}
            </div>
        `;

        // Display results
        document.getElementById('interestsUsed').textContent = data.interests_searched.join(', ');

        if (data.usage) {
            document.getElementById('usageInfo').textContent =
                `Tokens: ${data.usage.input_tokens + data.usage.output_tokens} | Cost: $${data.usage.total_cost}`;
        }

        // Display topics with filtering stats
        list.innerHTML = filteringStats;
        displayTrendingTopics(data.topics);
        container.style.display = 'block';

        showMessage(`Found ${data.topics_returned} unique trending topics!`, 'success');

    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    } finally {
        btn.disabled = false;
        loading.style.display = 'none';
    }
}

// Store topics globally for access by onclick handlers
let allTopicsData = [];

function displayTrendingTopics(topics) {
    const list = document.getElementById('trendingTopicsList');

    if (!topics || topics.length === 0) {
        list.innerHTML += '<p style="text-align: center; color: var(--text-muted); padding: 40px;">No trending topics found</p>';
        return;
    }

    // Store topics data globally
    allTopicsData = topics;

    const topicsHTML = topics.map((topic, index) => {
        // Check for both 'citations' and 'links' fields
        const citations = topic.citations || topic.links || [];
        const hasCitations = Array.isArray(citations) && citations.length > 0;
        const hasFullDescription = topic.description && topic.description.length > 50 && topic.description !== topic.why_trending;
        const hasSEOKeywords = topic.seo_keywords && Array.isArray(topic.seo_keywords) && topic.seo_keywords.length > 0;

        return `
        <div style="background: var(--bg-secondary); padding: 20px; border-radius: 8px; margin-bottom: 15px; border: 1px solid var(--border-color); transition: all 0.2s;" id="topic-${index}">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px;">
                <h3 style="margin: 0; font-size: 18px; color: var(--text-primary); flex: 1;">
                    <span style="color: var(--accent-cyan); font-weight: 600;">${index + 1}.</span> ${topic.keyword}
                    ${topic.when_date ? `<span style="display: inline-block; margin-left: 10px; padding: 4px 8px; background: var(--accent-cyan); color: white; font-size: 11px; border-radius: 4px;">📅 ${topic.when_date}</span>` : ''}
                </h3>
                <div style="display: flex; gap: 10px;">
                    <button class="btn" style="padding: 8px 12px; font-size: 20px; background: none; border: 1px solid var(--border-color);"
                            onclick="toggleFavoriteTopic(${index})"
                            id="fav-btn-${index}"
                            title="Add to favorites">
                        ⭐
                    </button>
                    <button class="btn btn-primary" style="padding: 8px 16px; font-size: 13px;"
                            onclick="useTopicAsKeyword('${topic.keyword.replace(/'/g, "\\'")}')">
                        🔍 Search This
                    </button>
                </div>
            </div>

            <p style="margin: 10px 0; color: var(--text-secondary); font-size: 14px; line-height: 1.6;">
                <strong style="color: var(--error);">🔥 Why it's trending:</strong> ${topic.why_trending}
            </p>

            ${hasFullDescription ? `
            <div style="margin: 10px 0;">
                <button onclick="toggleDetails(${index})" class="btn" style="padding: 6px 12px; font-size: 12px; background: var(--bg-tertiary); border: none; color: var(--text-primary);">
                    <span id="details-btn-${index}">▶ Show Full Details</span>
                </button>
                <div id="details-${index}" style="display: none; margin-top: 10px; padding: 15px; background: rgba(19, 19, 26, 0.7); border-left: 3px solid var(--accent-cyan); border-radius: 4px;">
                    <p style="margin: 0; color: var(--text-primary); font-size: 13px; line-height: 1.6;">${topic.description}</p>
                </div>
            </div>
            ` : ''}

            ${hasCitations ? `
            <div style="margin: 15px 0;">
                <button onclick="toggleCitations(${index})" class="btn" style="padding: 6px 12px; font-size: 12px; background: rgba(52, 199, 89, 0.1); border: 1px solid var(--success); color: var(--text-primary);">
                    <span id="citations-btn-${index}">🔗 Show ${citations.length} Source${citations.length > 1 ? 's' : ''}</span>
                </button>
                <div id="citations-${index}" style="display: none; margin-top: 10px; padding: 15px; background: rgba(19, 19, 26, 0.7); border-left: 3px solid var(--success); border-radius: 4px;">
                    ${citations.map((url, i) => `
                        <div style="margin-bottom: 8px;">
                            <a href="${url}" target="_blank" rel="noopener noreferrer" style="color: var(--success); text-decoration: none; font-size: 12px; display: flex; align-items: center; gap: 5px;">
                                <span style="font-weight: 600;">[${i + 1}]</span>
                                <span style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${url}</span>
                                <span style="font-size: 10px;">↗</span>
                            </a>
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}

            ${hasSEOKeywords ? `
            <div style="margin: 15px 0;">
                <button onclick="toggleSEOKeywords(${index})" class="btn" style="padding: 6px 12px; font-size: 12px; background: rgba(255, 170, 0, 0.1); border: none; color: #856404;">
                    <span id="seo-btn-${index}">🏷️ Show ${topic.seo_keywords.length} SEO Keywords</span>
                </button>
                <div id="seo-${index}" style="display: none; margin-top: 10px; padding: 15px; background: rgba(255, 170, 0, 0.1); border-left: 3px solid #856404; border-radius: 4px;">
                    <div style="display: flex; flex-wrap: wrap; gap: 8px;">
                        ${topic.seo_keywords.map(kw => `
                            <span style="background: var(--bg-secondary); padding: 4px 10px; border-radius: 15px; font-size: 12px; color: #856404; border: 1px solid #856404;">${kw}</span>
                        `).join('')}
                    </div>
                </div>
            </div>
            ` : ''}

            ${topic.source_search ? `<p style="margin: 5px 0; color: var(--text-muted); font-size: 12px; font-style: italic;">Source: ${topic.source_search}</p>` : ''}
        </div>
        `;
    }).join('');

    list.innerHTML += topicsHTML;
}

function toggleDetails(index) {
    const details = document.getElementById(`details-${index}`);
    const btn = document.getElementById(`details-btn-${index}`);
    if (details.style.display === 'none') {
        details.style.display = 'block';
        btn.textContent = '▼ Hide Full Details';
    } else {
        details.style.display = 'none';
        btn.textContent = '▶ Show Full Details';
    }
}

function toggleCitations(index) {
    const citations = document.getElementById(`citations-${index}`);
    const btn = document.getElementById(`citations-btn-${index}`);
    const citationsCount = citations.querySelectorAll('a').length;
    if (citations.style.display === 'none') {
        citations.style.display = 'block';
        btn.textContent = `🔗 Hide ${citationsCount} Source${citationsCount > 1 ? 's' : ''}`;
    } else {
        citations.style.display = 'none';
        btn.textContent = `🔗 Show ${citationsCount} Source${citationsCount > 1 ? 's' : ''}`;
    }
}

function toggleSEOKeywords(index) {
    const seo = document.getElementById(`seo-${index}`);
    const btn = document.getElementById(`seo-btn-${index}`);
    const seoCount = seo.querySelectorAll('span').length;
    if (seo.style.display === 'none') {
        seo.style.display = 'block';
        btn.textContent = `🏷️ Hide ${seoCount} SEO Keywords`;
    } else {
        seo.style.display = 'none';
        btn.textContent = `🏷️ Show ${seoCount} SEO Keywords`;
    }
}

function useTopicAsKeyword(keyword) {
    // Fill in the keyword field and switch to videos tab
    document.getElementById('keyword').value = keyword;
    switchTab('videos');

    // Scroll to top
    window.scrollTo({top: 0, behavior: 'smooth'});

    showMessage(`Keyword set to: "${keyword}". Ready to search!`, 'success');
}

async function toggleFavoriteTopic(index) {
    const topic = allTopicsData[index];
    if (!topic) {
        showMessage('Topic data not found', 'error');
        return;
    }
    const btn = document.getElementById(`fav-btn-${index}`);

    try {
        // Check if already favorited by checking button style
        const isFavorited = btn.style.background === 'rgb(241, 196, 15)' || btn.style.background === '#f1c40f';

        const response = await fetch('/api/trends/favorite-topics', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                action: isFavorited ? 'remove' : 'add',
                topic: topic,
                keyword: topic.keyword
            })
        });

        const data = await response.json();

        if (data.success) {
            // Toggle button style
            if (isFavorited) {
                btn.style.background = 'none';
                btn.title = 'Add to favorites';
                showMessage('Removed from favorites', 'info');
            } else {
                btn.style.background = '#f1c40f';
                btn.title = 'Remove from favorites';
                showMessage('Added to favorites!', 'success');
            }

            // Reload favorites if we're on that tab
            loadFavoriteTopics();
            updateFavoritesCount();  // Update count in Favorites header
        } else {
            showMessage(data.message || 'Operation failed', 'error');
        }

    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    }
}

async function loadFavoriteTopics() {
    try {
        const response = await fetch('/api/trends/favorite-topics');
        const data = await response.json();

        if (data.success && data.favorites && data.favorites.length > 0) {
            const favContainer = document.getElementById('favoriteTopicsList');
            if (!favContainer) return; // Container doesn't exist yet

            favContainer.innerHTML = data.favorites.map((topic, index) => {
                const citations = topic.citations || topic.links || [];
                const hasCitations = Array.isArray(citations) && citations.length > 0;
                const hasSEOKeywords = topic.seo_keywords && Array.isArray(topic.seo_keywords) && topic.seo_keywords.length > 0;

                return `
                <div style="background: var(--bg-secondary); padding: 20px; border-radius: 8px; margin-bottom: 15px; border: 1px solid var(--border-color); border-left: 4px solid #f1c40f;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px;">
                        <h3 style="margin: 0; font-size: 18px; color: var(--text-primary); flex: 1;">
                            ⭐ ${topic.keyword}
                        </h3>
                        <div style="display: flex; gap: 10px;">
                            <button class="btn" style="padding: 8px 12px; font-size: 16px; background: var(--error); color: white; border: none;"
                                    onclick="removeFavoriteTopic('${topic.keyword.replace(/'/g, "\\'")}')">
                                🗑️ Remove
                            </button>
                            <button class="btn btn-primary" style="padding: 8px 16px; font-size: 13px;"
                                    onclick="useTopicAsKeyword('${topic.keyword.replace(/'/g, "\\'")}')">
                                🔍 Search This
                            </button>
                        </div>
                    </div>
                    <p style="margin: 10px 0; color: var(--text-secondary); font-size: 14px; line-height: 1.6;">
                        <strong style="color: var(--error);">🔥 Why it's trending:</strong> ${topic.why_trending || topic.description}
                    </p>
                    ${topic.when_date ? `<p style="margin: 5px 0; color: var(--text-secondary); font-size: 13px;">📅 When: ${topic.when_date}</p>` : ''}

                    ${hasSEOKeywords ? `
                    <div style="margin: 15px 0;">
                        <button onclick="toggleFavSEOKeywords(${index})" class="btn" style="padding: 6px 12px; font-size: 12px; background: rgba(255, 170, 0, 0.1); border: none; color: #856404;">
                            <span id="fav-seo-btn-${index}">🏷️ Show ${topic.seo_keywords.length} SEO Keywords</span>
                        </button>
                        <div id="fav-seo-${index}" style="display: none; margin-top: 10px; padding: 15px; background: rgba(255, 170, 0, 0.1); border-left: 3px solid #856404; border-radius: 4px;">
                            <div style="display: flex; flex-wrap: wrap; gap: 8px;">
                                ${topic.seo_keywords.map(kw => `
                                    <span style="background: var(--bg-secondary); padding: 4px 10px; border-radius: 15px; font-size: 12px; color: #856404; border: 1px solid #856404;">${kw}</span>
                                `).join('')}
                            </div>
                        </div>
                    </div>
                    ` : ''}

                    ${hasCitations ? `
                    <div style="margin: 15px 0;">
                        <button onclick="toggleFavCitations(${index})" class="btn" style="padding: 6px 12px; font-size: 12px; background: #d4edda; border: none; color: #155724;">
                            <span id="fav-cite-btn-${index}">🔗 Show ${citations.length} Source${citations.length > 1 ? 's' : ''}</span>
                        </button>
                        <div id="fav-cite-${index}" style="display: none; margin-top: 10px; padding: 15px; background: #d4edda; border-left: 3px solid #28a745; border-radius: 4px;">
                            ${citations.map((url, idx) => `
                                <div style="margin-bottom: 8px;">
                                    <a href="${url}" target="_blank" style="color: #155724; text-decoration: none; font-size: 12px;">
                                        [${idx + 1}] ${url}
                                    </a>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                    ` : ''}

                    <p style="margin: 5px 0; color: var(--text-muted); font-size: 12px;">
                        Saved: ${new Date(topic.favorited_at || topic.added_at).toLocaleDateString()}
                    </p>
                </div>
                `;
            }).join('');
        }
    } catch (error) {
        console.error('Error loading favorite topics:', error);
    }
}

async function loadSavedDiscoverResults() {
    try {
        const response = await fetch('/api/trends/discover-topics');
        const data = await response.json();

        if (data.success && data.topics && data.topics.length > 0) {
            // Display the saved results
            const container = document.getElementById('trendingTopicsContainer');
            const list = document.getElementById('trendingTopicsList');

            // Display filtering stats
            const savedDate = data.timestamp ? new Date(data.timestamp).toLocaleString() : 'Unknown';
            const filteringStats = `
                <div style="background: var(--bg-tertiary); padding: 15px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; color: var(--text-primary);">
                    <strong>🔍 Last Discovery Results:</strong> <em style="color: var(--text-secondary);">(Saved: ${savedDate})</em><br>
                    ✓ Searches completed: ${data.successful_searches}/${data.total_searches}<br>
                    ✓ Total topics found: ${data.total_topics_found}<br>
                    ✓ Duplicates removed: ${data.duplicates_removed}<br>
                    ✓ Unique topics: ${data.unique_topics}
                </div>
            `;

            // Display results
            if (data.interests_searched && data.interests_searched.length > 0) {
                document.getElementById('interestsUsed').textContent = data.interests_searched.join(', ');
            }

            // Display topics with filtering stats
            list.innerHTML = filteringStats;
            displayTrendingTopics(data.topics);
            container.style.display = 'block';

            console.log(`Loaded ${data.topics.length} saved discover results from ${savedDate}`);
        }
    } catch (error) {
        // Silently fail if no saved results exist
        console.log('No saved discover results found');
    }
}

function toggleFavSEOKeywords(index) {
    const seo = document.getElementById(`fav-seo-${index}`);
    const btn = document.getElementById(`fav-seo-btn-${index}`);
    if (seo && btn) {
        const seoCount = seo.querySelectorAll('span').length;
        if (seo.style.display === 'none') {
            seo.style.display = 'block';
            btn.textContent = `🏷️ Hide ${seoCount} SEO Keywords`;
        } else {
            seo.style.display = 'none';
            btn.textContent = `🏷️ Show ${seoCount} SEO Keywords`;
        }
    }
}

function toggleFavCitations(index) {
    const citations = document.getElementById(`fav-cite-${index}`);
    const btn = document.getElementById(`fav-cite-btn-${index}`);
    if (citations && btn) {
        const citationsCount = citations.querySelectorAll('a').length;
        if (citations.style.display === 'none') {
            citations.style.display = 'block';
            btn.textContent = `🔗 Hide ${citationsCount} Source${citationsCount > 1 ? 's' : ''}`;
        } else {
            citations.style.display = 'none';
            btn.textContent = `🔗 Show ${citationsCount} Source${citationsCount > 1 ? 's' : ''}`;
        }
    }
}

// Generic toggle function for sections
function toggleSection(contentId, toggleId) {
    const content = document.getElementById(contentId);
    const toggle = document.getElementById(toggleId);
    if (content && toggle) {
        if (content.style.display === 'none') {
            content.style.display = 'block';
            toggle.textContent = '▼';
        } else {
            content.style.display = 'none';
            toggle.textContent = '▶';
        }
    }
}

async function removeFavoriteTopic(keyword) {
    try {
        const response = await fetch('/api/trends/favorite-topics', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                action: 'remove',
                keyword: keyword
            })
        });

        const data = await response.json();

        if (data.success) {
            showMessage('Removed from favorites', 'info');
            loadFavoriteTopics();
            updateFavoritesCount();  // Update count in Favorites header
        } else {
            showMessage(data.message || 'Failed to remove', 'error');
        }
    } catch (error) {
        showMessage(`Error: ${error.message}`, 'error');
    }
}
