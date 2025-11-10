# Phase 2: Cloud Dashboard Development

## Project Overview

This project demonstrates a cloud-native architecture using Azure services to analyze and visualize nutritional data.

## Architecture

- **Frontend**: Azure Static Web Apps (React Dashboard)
- **Backend**: Azure Functions (Python API)
- **Storage**: Azure Blob Storage (Dataset)

## Deployed URLs

- Dashboard: https://diet-dashboard.azurestaticapps.net
- API Endpoint: https://diet-analysis-func.azurewebsites.net/api/DietAnalysis

## Features

- 4 Interactive visualizations (Bar, Scatter, Heatmap, Pie)
- Real-time data filtering
- Multiple API endpoints (Insights, Recipes, Clusters)
- Responsive design

## Local Development

### Backend

```bash
cd backend
pip install -r requirements.txt
func start
```

### Frontend

Open `frontend/index.html` in browser or use live server

## Deployment

See `docs/deployment-guide.md` for detailed instructions

## Technologies

- Azure Functions (Python 3.9)
- Azure Blob Storage
- Azure Static Web Apps
- React 18
- Recharts
- Tailwind CSS
