import pandas as pd
import numpy as np


def main():
    # Create a sample DataFrame
    data = {
        'A': [1, 2, np.nan, 4],
        'B': [5, np.nan, 7, 8],
        'C': ['foo', 'bar', 'baz', 'qux']
    }
    df = pd.DataFrame(data)

    print("Original DataFrame:")
    print(df)

    # Fill NaN values with a specified value
    df_filled = df.fillna(0)
    print("\nDataFrame after filling NaN values with 0:")
    print(df_filled)

    # Drop rows with any NaN values
    df_dropped = df.dropna()
    print("\nDataFrame after dropping rows with NaN values:")
    print(df_dropped)


if __name__ == "__main__":
    main()