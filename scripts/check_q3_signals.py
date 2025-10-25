import pandas as pd

def main():
    signals = pd.read_csv('results/signals_2025-10-24.csv')
    signals['date'] = pd.to_datetime(signals['date'])
    
    q3_signals = signals[(signals['date'] >= '2023-09-05') & (signals['date'] <= '2023-09-29')]
    print(f'Q3 2023 signals: {len(q3_signals)}')
    print(f'Q3 2023 BUY signals: {len(q3_signals[q3_signals["rec_type"] == "BUY"])}')
    print(f'Q3 2023 SELL signals: {len(q3_signals[q3_signals["rec_type"] == "SELL"])}')
    
    if len(q3_signals) > 0:
        print(f'\nQ3 2023 signal dates: {sorted(q3_signals["date"].unique())}')
        print(f'Sample Q3 signals:')
        print(q3_signals[['date', 'symbol', 'rec_type', 'score']].head(5))

if __name__ == "__main__":
    main()

