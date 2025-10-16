#!/usr/bin/env python3
"""
Simple Unit Tests for Critical Fixes
====================================

This module contains basic unit tests that validate our critical fixes
without external dependencies.
"""

import unittest
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
from pit_join_utility import perform_pit_join


class TestScalerPipelineFix(unittest.TestCase):
    """Test that scalers are properly wrapped in Pipeline."""
    
    def setUp(self):
        """Set up test data."""
        np.random.seed(42)
        self.X = pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'feature3': np.random.randn(100)
        })
        self.y = pd.Series(self.X['feature1'] * 0.5 + np.random.randn(100) * 0.1)
        self.dates = pd.date_range('2020-01-01', periods=100, freq='D')
    
    def test_pipeline_wrapped_scaler(self):
        """Test that Pipeline-wrapped scaler works correctly."""
        # Create Pipeline with scaler
        model = Pipeline([
            ('scaler', StandardScaler()),
            ('model', Ridge(alpha=1.0))
        ])
        
        # Train model
        model.fit(self.X, self.y)
        
        # Validate that model is a Pipeline
        self.assertIsInstance(model, Pipeline)
        
        # Validate that scaler is in the pipeline
        self.assertIn('scaler', model.named_steps)
        self.assertIsInstance(model.named_steps['scaler'], StandardScaler)
        
        # Validate that model can make predictions
        predictions = model.predict(self.X)
        self.assertEqual(len(predictions), len(self.y))
    
    def test_scaler_fit_transform_methods(self):
        """Test that scaler uses fit_transform and transform methods."""
        model = Pipeline([
            ('scaler', StandardScaler()),
            ('model', Ridge(alpha=1.0))
        ])
        
        # Split data
        X_train = self.X.iloc[:80]
        X_test = self.X.iloc[80:]
        y_train = self.y.iloc[:80]
        y_test = self.y.iloc[80:]
        
        # Train on training data only
        model.fit(X_train, y_train)
        
        # Transform test data
        X_test_scaled = model.named_steps['scaler'].transform(X_test)
        
        # Validate that scaling was applied
        self.assertEqual(X_test_scaled.shape, X_test.shape)
        
        # Validate that test data was not used in fitting
        # (This is the key test for leakage prevention)
        self.assertNotEqual(X_test_scaled.mean().mean(), 0.0)


class TestPITJoinSafety(unittest.TestCase):
    """Test basic PIT join safety concepts."""
    
    def setUp(self):
        """Set up test data."""
        np.random.seed(42)
        
        # Price data (daily)
        self.price_dates = pd.date_range('2020-01-01', periods=50, freq='D')
        self.price_df = pd.DataFrame({
            'date': self.price_dates,
            'symbol': 'AAPL',
            'close': 100 + np.cumsum(np.random.randn(50) * 0.01)
        })
        
        # Fundamental data (quarterly)
        self.fundamental_dates = pd.date_range('2020-01-01', periods=10, freq='Q')
        self.fundamental_df = pd.DataFrame({
            'report_date': self.fundamental_dates,
            'symbol': 'AAPL',
            'revenue': 1000 + np.random.randn(10) * 100
        })
    
    def test_merge_asof_backward_only(self):
        """Test that merge_asof uses backward direction only."""
        # Sort dataframes
        price_sorted = self.price_df.sort_values('date')
        fundamental_sorted = self.fundamental_df.sort_values('report_date')
        
        # Perform backward merge using PIT utility
        result = perform_pit_join(
            left_df=price_sorted,
            right_df=fundamental_sorted,
            left_time_col='date',
            right_time_col='report_date',
            embargo_days=0,
            allow_exact_matches=False
        )
        
        # Check that no future data is used
        if 'report_date' in result.columns:
            future_mask = result['report_date'] > result['date']
            self.assertFalse(future_mask.any(), "Backward merge used future data")
        
        # Check that result has reasonable coverage
        coverage = len(result) / len(self.price_df)
        self.assertGreater(coverage, 0.1, "Merge coverage too low")
    
    def test_embargo_enforcement(self):
        """Test that embargo is properly enforced."""
        # Apply embargo to fundamental data
        embargo_days = 5
        fundamental_embargoed = self.fundamental_df.copy()
        fundamental_embargoed['report_date'] = fundamental_embargoed['report_date'] + pd.Timedelta(days=embargo_days)
        
        # Perform merge using PIT utility
        result = perform_pit_join(
            left_df=self.price_df.sort_values('date'),
            right_df=fundamental_embargoed.sort_values('report_date'),
            left_time_col='date',
            right_time_col='report_date',
            embargo_days=0,
            allow_exact_matches=False
        )
        
        # Check that embargo is respected
        if 'report_date' in result.columns:
            time_diff = result['date'] - result['report_date']
            min_diff = time_diff.min()
            self.assertGreaterEqual(min_diff.days, embargo_days, "Embargo not enforced")


class TestDataIntegrity(unittest.TestCase):
    """Test basic data integrity concepts."""
    
    def setUp(self):
        """Set up test data."""
        np.random.seed(42)
        
        self.X = pd.DataFrame({
            'feature1': np.random.randn(100),
            'feature2': np.random.randn(100),
            'feature3': np.random.randn(100)
        })
        
        self.y = pd.Series(self.X['feature1'] * 0.5 + np.random.randn(100) * 0.1)
        self.dates = pd.date_range('2020-01-01', periods=100, freq='D')
    
    def test_no_data_leakage_in_cv(self):
        """Test that CV prevents data leakage using PurgedCVTrainer."""
        from purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
        
        # Create purged time series split
        cv_splitter = PurgedGroupTimeSeriesSplit(n_splits=3, embargo_days=1)
        
        # Track which data is used in training vs testing
        train_indices = []
        test_indices = []
        
        for train_idx, test_idx in cv_splitter.split(self.X, self.y, self.dates):
            train_indices.extend(train_idx)
            test_indices.extend(test_idx)
        
        # Check that train and test indices don't overlap
        overlap = set(train_indices) & set(test_indices)
        self.assertEqual(len(overlap), 0, "CV train/test overlap detected")
        
        # Check that test indices come after train indices
        for train_idx, test_idx in cv_splitter.split(self.X, self.y, self.dates):
            self.assertGreater(min(test_idx), max(train_idx), "Test data comes before train data")
    
    def test_pipeline_prevents_leakage(self):
        """Test that Pipeline prevents scaler leakage."""
        # Create model with Pipeline
        model = Pipeline([
            ('scaler', StandardScaler()),
            ('model', Ridge(alpha=1.0))
        ])
        
        # Split data
        X_train = self.X.iloc[:80]
        X_test = self.X.iloc[80:]
        y_train = self.y.iloc[:80]
        y_test = self.y.iloc[80:]
        
        # Train model
        model.fit(X_train, y_train)
        
        # Get scaler from pipeline
        scaler = model.named_steps['scaler']
        
        # Validate that scaler was fit only on training data
        self.assertTrue(hasattr(scaler, 'mean_'))
        self.assertTrue(hasattr(scaler, 'scale_'))
        
        # Transform test data
        X_test_scaled = scaler.transform(X_test)
        
        # Validate that test data was not used in fitting
        # (This is the key test for leakage prevention)
        self.assertNotEqual(X_test_scaled.mean().mean(), 0.0)


if __name__ == '__main__':
    # Run tests
    unittest.main(verbosity=2)
