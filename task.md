I need to do the following in a notebook
1. Filter out only the orders that were delivered on the same day as they were placed
2. Assign a hex_id (at level 11, configurable) to these orders
3. Assign a zone id (point exists inside the polygon from zone csv), flag the cases which have more than one polygons via a separate column (polygon  existence list, contains list of zone_ids under which this point lies)



I am now planning to study h3 level demand forecasting for the count of orders delivered at an hourly level. I can do this in two ways
1. single h3 level forecasts at an hourly level that get better as time passes through the day
   1. create a single state vector to represent history (delivery velocity, total deliveries till now etc features), features to identify which zones this grid belongs to
2. Multi level, forecast orders at zone level then redistribute on h3 level via mixed density networks

What are the pros and cons of both approaches 


Now use parallel agents to analyse the high mae rows and tell me if you find out any interesting patterns. Finally collate your findings in the working session and relevant markdowns 



1. "Slot-level demand — since each (zone, slot_hour, forecast_hour) cell has its own model, slot 18 and slot 11 never contaminate each other." -> what do you mean by this statement? Do (zone, slot_hour, forecast_hour) have different model wts?


1. (zone, slot_hour, forecast_hour) -> mean/std, median, p25 etc of previous n days total slot_hour delivered orders -> tell me your understanding of this with an example
2. (zone, slot_hour, forecast_hour) -> mean, std, median, p25 etc of previous n days total day level delivered orders -> tell me your understanding of this with an example
3. (zone, slot_hour, forecast_hour) -> mean, std, median, p25, p50 etc of previous n days (forecast_hour, slot_hour) total orders delivered until forecast_hour in the slot hour -> tell me your understanding of this with an example


currently the slot hours do not now about the status of the other slot hours at that forecast hour, let's do another iteration augmenting iter6, add mean, std, min, max of the other slots at that particular slot hour, tell me your understanding about this before implmentation


1. Use the hour level forecasted demand. Learn probability distribution conditioned on forecasted hour and slot_hour of an order getting delivered at a particular slot_hour at that particular forecast_hour in that particular zone. P(order_delivery in segment i | forecast_hour, slot_hour) and then use iter6 to get forecasted order count (=n), then distribute n according to the probability distribution (by sampling)
2. use a hybrid approach, where I'll predict the demand directly for strong segments (using an pparoach like iter6 for these segments only), substract this predicted demand from iter6 model predicted demand for that fh and sh, then use the above approach for the remaining orders to distribute the orders in the remaining segment
3. Predict the demand for each segment using a single model but using an embedding for segments (prepared from mlp on segment features like area, cetnroid lat, lng etc geo features), basically a multihorizon multinomial ts, but this may not work, therefore we could create an embedding for segments using geo features and use that in the iter6 model




I observed a few graphs and realised something interesting, in the 5-10 tier a segments I observed, there are busrts of activities in each slot_hour at a      
  given forecast hour, what i mean to say is, people living in a segment may decide to order at particular forecast hour the count of orders will remain static  
  after that, in other words after that hour the error in prediction goes down for that segment. And people from different segments may have different delivery slot preferences. I want to learn a individual models first for these 37 tier one segments similar to iter6, but I want to add the following features as well
  1. cumulative final count in morning slots (start to 14) and even slots (14 to end) at that fh for that day (to capture if maybe someone forgot to order groceris in the morning and realised later)
  2. final count in morning slots (start to 14) and even slots (14 to end) for previous 2 days (to capture if maybe someone forgot to order gorceries and realised today)

Ask questions if you have any



I am not sure if training a slot wise ts model for each tier A segment and then redistributing demand to forecast hours (learned from history) will produce similar results or better. Help think this through. Ask questions if confused