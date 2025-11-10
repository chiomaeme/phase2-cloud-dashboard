import logging
import json
import azure.functions as func
from azure.storage.blob import BlobServiceClient
import pandas as pd
import numpy as np
import io
import os

def main(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Nutritional Insights function triggered.')

    # Enable CORS for frontend access
    headers = {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Content-Type': 'application/json'
    }

    # Handle OPTIONS request for CORS
    if req.method == 'OPTIONS':
        return func.HttpResponse(status_code=200, headers=headers)

    try:
        # Get parameters
        data_type = req.params.get('type', 'insights')
        diet_filter = req.params.get('diet', 'all')
        
        # Get Azure Storage connection string from environment
        connection_string = os.environ.get('AzureWebJobsStorage')
        
        if not connection_string:
            raise ValueError("Storage connection string not found")
        
        # Connect to blob storage
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        container_name = "diet-data"  
        blob_name = "diets_dataset.csv"
        
        # Download blob
        blob_client = blob_service_client.get_blob_client(
            container=container_name, 
            blob=blob_name
        )
        
        blob_data = blob_client.download_blob()
        csv_data = blob_data.readall()
        
        # Read CSV into pandas DataFrame
        df = pd.read_csv(io.BytesIO(csv_data))
        
        # Data cleaning
        df = df.dropna()
        df.columns = df.columns.str.strip()
        
        # Apply diet filter if specified
        if diet_filter != 'all' and 'Diet_type' in df.columns:
            df = df[df['Diet_type'].str.lower() == diet_filter.lower()]
        
        # Prepare response based on type
        if data_type == 'recipes':
            response_data = get_recipes_data(df)
        elif data_type == 'clusters':
            response_data = get_clusters_data(df)
        else:  # insights
            response_data = get_insights_data(df)
        
        # Return JSON response
        return func.HttpResponse(
            body=json.dumps(response_data),
            status_code=200,
            headers=headers
        )
        
    except Exception as e:
        logging.error(f"Error processing request: {str(e)}")
        error_response = {
            'error': str(e),
            'message': 'Failed to process nutritional analysis'
        }
        return func.HttpResponse(
            body=json.dumps(error_response),
            status_code=500,
            headers=headers
        )


def get_insights_data(df):
    """Generate nutritional insights data for dashboard"""
    
    insights = {
        'barChartData': [],
        'scatterData': [],
        'heatmapData': [],
        'pieChartData': [],
        'dietTypes': []
    }
    
    # BAR CHART DATA: Average macronutrients by diet type
    if 'Diet_type' in df.columns:
        diet_groups = df.groupby('Diet_type').agg({
            'Protein(g)': 'mean',
            'Carbs(g)': 'mean',
            'Fat(g)': 'mean'
        }).reset_index()
        
        for _, row in diet_groups.iterrows():
            insights['barChartData'].append({
                'dietType': row['Diet_type'],
                'protein': round(float(row['Protein(g)']), 1),
                'carbs': round(float(row['Carbs(g)']), 1),
                'fat': round(float(row['Fat(g)']), 1)
            })
        
        # Get unique diet types
        insights['dietTypes'] = sorted(df['Diet_type'].unique().tolist())
    
    # SCATTER DATA: Protein vs Carbs relationship
    if 'Protein(g)' in df.columns and 'Carbs(g)' in df.columns and 'Diet_type' in df.columns:
        # Sample data points for scatter plot (limit to 50 points for performance)
        sample_df = df.sample(n=min(50, len(df)))
        
        for _, row in sample_df.iterrows():
            insights['scatterData'].append({
                'protein': round(float(row['Protein(g)']), 1),
                'carbs': round(float(row['Carbs(g)']), 1),
                'dietType': row['Diet_type']
            })
    
    # HEATMAP DATA: Nutrient correlations
    if all(col in df.columns for col in ['Protein(g)', 'Carbs(g)', 'Fat(g)']):
        # Calculate correlation matrix
        numeric_df = df[['Protein(g)', 'Carbs(g)', 'Fat(g)']].copy()
        corr_matrix = numeric_df.corr()
        
        correlations = [
            {
                'nutrient': 'Protein-Carbs',
                'correlation': round(float(corr_matrix.loc['Protein(g)', 'Carbs(g)']), 2)
            },
            {
                'nutrient': 'Protein-Fat',
                'correlation': round(float(corr_matrix.loc['Protein(g)', 'Fat(g)']), 2)
            },
            {
                'nutrient': 'Carbs-Fat',
                'correlation': round(float(corr_matrix.loc['Carbs(g)', 'Fat(g)']), 2)
            }
        ]
        
        # Add calculated correlations
        # Protein to Carbs ratio
        if (df['Carbs(g)'] != 0).any():
            protein_carb_ratio = (df['Protein(g)'] / (df['Carbs(g)'] + 1)).corr(df['Fat(g)'])
            if not np.isnan(protein_carb_ratio):
                correlations.append({
                    'nutrient': 'P/C Ratio-Fat',
                    'correlation': round(float(protein_carb_ratio), 2)
                })
        
        # Total macros correlation
        df['Total_Macros'] = df['Protein(g)'] + df['Carbs(g)'] + df['Fat(g)']
        total_protein_corr = df['Total_Macros'].corr(df['Protein(g)'])
        if not np.isnan(total_protein_corr):
            correlations.append({
                'nutrient': 'Total-Protein',
                'correlation': round(float(total_protein_corr), 2)
            })
        
        insights['heatmapData'] = correlations[:5]
    
    # PIE CHART DATA: Recipe distribution by diet type
    if 'Diet_type' in df.columns:
        diet_counts = df['Diet_type'].value_counts()
        
        colors = ['#10b981', '#ef4444', '#f59e0b', '#3b82f6', '#8b5cf6', '#ec4899', '#06b6d4']
        
        for idx, (diet, count) in enumerate(diet_counts.items()):
            insights['pieChartData'].append({
                'name': diet,
                'value': int(count),
                'color': colors[idx % len(colors)]
            })
    
    return insights


def get_recipes_data(df):
    """Generate recipe-related data"""
    
    recipes = {
        'totalRecipes': len(df),
        'recipesByDiet': [],
        'topRecipes': [],
        'cuisineDistribution': []
    }
    
    # Recipes by diet type
    if 'Diet_type' in df.columns:
        diet_counts = df['Diet_type'].value_counts()
        recipes['recipesByDiet'] = [
            {'diet': diet, 'count': int(count)}
            for diet, count in diet_counts.items()
        ]
    
    # Top recipes with their details
    if 'Recipe_name' in df.columns and 'Diet_type' in df.columns:
        # Get diverse sample recipes
        sample_recipes = df.groupby('Diet_type').head(2)  # 2 from each diet type
        
        recipe_list = []
        for _, row in sample_recipes.iterrows():
            recipe_info = {
                'name': row['Recipe_name'],
                'diet': row['Diet_type'],
                'protein': round(float(row['Protein(g)']), 1) if 'Protein(g)' in row else 0,
                'carbs': round(float(row['Carbs(g)']), 1) if 'Carbs(g)' in row else 0,
                'fat': round(float(row['Fat(g)']), 1) if 'Fat(g)' in row else 0
            }
            
            if 'Cuisine_type' in row:
                recipe_info['cuisine'] = row['Cuisine_type']
            
            recipe_list.append(recipe_info)
        
        recipes['topRecipes'] = recipe_list[:10]
    
    # Cuisine distribution
    if 'Cuisine_type' in df.columns:
        cuisine_counts = df['Cuisine_type'].value_counts().head(10)
        recipes['cuisineDistribution'] = [
            {'cuisine': cuisine, 'count': int(count)}
            for cuisine, count in cuisine_counts.items()
        ]
    
    return recipes


def get_clusters_data(df):
    """Generate clustering analysis data based on macronutrient profiles"""
    
    clusters = {
        'totalDataPoints': len(df),
        'clusters': [],
        'clusterSummary': []
    }
    
    # Cluster by diet type (natural clustering)
    if 'Diet_type' in df.columns:
        for diet_type in df['Diet_type'].unique():
            diet_df = df[df['Diet_type'] == diet_type]
            
            cluster_info = {
                'clusterName': diet_type,
                'size': len(diet_df),
                'avgProtein': round(float(diet_df['Protein(g)'].mean()), 1),
                'avgCarbs': round(float(diet_df['Carbs(g)'].mean()), 1),
                'avgFat': round(float(diet_df['Fat(g)'].mean()), 1)
            }
            
            # Calculate macronutrient ratios
            total_macros = cluster_info['avgProtein'] + cluster_info['avgCarbs'] + cluster_info['avgFat']
            if total_macros > 0:
                cluster_info['proteinPercent'] = round((cluster_info['avgProtein'] / total_macros) * 100, 1)
                cluster_info['carbsPercent'] = round((cluster_info['avgCarbs'] / total_macros) * 100, 1)
                cluster_info['fatPercent'] = round((cluster_info['avgFat'] / total_macros) * 100, 1)
            
            # Add cuisine diversity if available
            if 'Cuisine_type' in diet_df.columns:
                cluster_info['cuisineCount'] = len(diet_df['Cuisine_type'].unique())
                cluster_info['topCuisine'] = diet_df['Cuisine_type'].mode()[0] if len(diet_df) > 0 else 'Unknown'
            
            clusters['clusters'].append(cluster_info)
    
    # Summary statistics
    if len(clusters['clusters']) > 0:
        all_proteins = [c['avgProtein'] for c in clusters['clusters']]
        all_carbs = [c['avgCarbs'] for c in clusters['clusters']]
        all_fats = [c['avgFat'] for c in clusters['clusters']]
        
        clusters['clusterSummary'] = [
            {
                'metric': 'Highest Protein Diet',
                'value': clusters['clusters'][all_proteins.index(max(all_proteins))]['clusterName'],
                'amount': f"{max(all_proteins)}g"
            },
            {
                'metric': 'Highest Carbs Diet',
                'value': clusters['clusters'][all_carbs.index(max(all_carbs))]['clusterName'],
                'amount': f"{max(all_carbs)}g"
            },
            {
                'metric': 'Highest Fat Diet',
                'value': clusters['clusters'][all_fats.index(max(all_fats))]['clusterName'],
                'amount': f"{max(all_fats)}g"
            },
            {
                'metric': 'Total Diet Types',
                'value': str(len(clusters['clusters'])),
                'amount': f"{len(df)} recipes"
            }
        ]
    
    return clusters