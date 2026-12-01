最小二乘目标为 \[\min_\beta \sum_{i=1}^{n}(y_i-\hat y_i)^2.\]
线性模型令 \(\hat y=\beta_0+\beta_1x\)；二次模型增加 \(\beta_2x^2\)。先以五折交叉验证比较 RMSE，再决定是否接受额外复杂度。