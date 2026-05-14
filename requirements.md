## A Simple UI:

User can select one out of three options, (for example "What is your favorite color?" Red, Green, Don’t care. 

Post the selection to server. 

As response, the User is presented with the statistics (results) of the percentages of selections made by all other users so far. For example, Red - 20%, Green – 60%, Don’t care – 20%

Server-side code that serves the UI request and provides the correct response, taking into account all posts from all clients (to all servers) till that time.

## Important notes:

You should support scalling and assume more than one load balanced servers.

You cannot use a database or any other external server. You can only use the servers serving the poll.

In your code, you can use something like the following line with the list of servers IP addresses (for example):

    server_ips = ['192.168.1.1', '192.168.1.2', '192.168.1.3']

The solution is required to be correct, efficiency is not important for this task