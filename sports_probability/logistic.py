"""Sports-only logistic model with train-only preprocessing."""
import math


def _sigmoid(x):
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


class LogisticDD:
    def fit(self, examples, *, steps=500, learning_rate=0.1, penalty=0.01):
        if len(examples)<20 or {e["label"] for e in examples}!={0,1}:
            raise ValueError("Insufficient training examples or classes")
        if steps<1 or learning_rate<=0 or penalty<0:
            raise ValueError("Invalid optimizer settings")
        self.keys = sorted({k for e in examples for k in e["features"]})
        self.scaling = {}
        for k in self.keys:
            values = [float(e["features"][k]) for e in examples if e["features"].get(k) is not None]
            if any(not math.isfinite(v) for v in values):
                raise ValueError("Nonfinite feature")
            mean = sum(values)/len(values) if values else 0
            scale = math.sqrt(sum((v-mean)**2 for v in values)/len(values)) if values else 0
            self.scaling[k] = (mean,scale or 1)
        xs = [self.vector(e["features"]) for e in examples]
        ys = [e["label"] for e in examples]
        self.weights = [0.0]*len(xs[0])
        for _ in range(steps):
            grad = [0.0]*len(self.weights)
            for x,y in zip(xs,ys):
                error = _sigmoid(sum(a*b for a,b in zip(x,self.weights)))-y
                for j,v in enumerate(x):
                    grad[j] += error*v
            self.weights = [w-learning_rate*(g/len(xs)+(penalty*w if j else 0))
                            for j,(w,g) in enumerate(zip(self.weights,grad))]
        return self

    def vector(self, features):
        result = [1.0]
        for k in self.keys:
            mean,scale = self.scaling[k]
            value = features.get(k)
            if value is not None and not math.isfinite(float(value)):
                raise ValueError("Nonfinite feature")
            result.extend([0.0 if value is None else (float(value)-mean)/scale,
                           float(value is None)])
        return result

    def predict(self, features):
        return _sigmoid(sum(a*b for a,b in zip(self.vector(features),self.weights)))


def evaluate(model, examples):
    if not examples:
        raise ValueError("Empty evaluation set")
    probabilities = [model.predict(e["features"]) for e in examples]
    labels = [e["label"] for e in examples]
    n = len(labels)
    clipped = [min(1-1e-12,max(1e-12,p)) for p in probabilities]
    return {"n":n,"brier":sum((p-y)**2 for p,y in zip(probabilities,labels))/n,
            "log_loss":-sum(y*math.log(p)+(1-y)*math.log1p(-p) for p,y in zip(clipped,labels))/n,
            "mean_probability":sum(probabilities)/n,"observed_rate":sum(labels)/n}
