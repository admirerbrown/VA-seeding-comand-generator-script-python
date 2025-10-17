1. build the command generator
   1. build the hist seeding section.
      1. identify the necessary parts of what we are trying to achieve
      2. what is the expectation of the command generator




##parts
1.takes an excelfile.
2.for each excel sheet we expect specific commands to be generated.
3. there are different types of hist files:
   1. insx files /cashflow data
   2. cas files /
   3. bm files
4. All hist files will have a meta_sheet
5. not all hist file seeding needs dates


##progress report for the command generator.py 02-10-25
currently it takes excel file, processes it and determines what commands to return. using the filetype as key to generate the appropriate command.

##done: write the commands logic --done. each command is generated per the seeding type

##todo: add the other hist commands apart from insx and cas

eg call
❯ source venv/bin/activate && python3 -m src.va_command_generator.command_generator /home/admirer/Downloads/insx-seeder --env local --start-date 1802 --end-date 2001 --fileversion 230218
Processing: /home/admirer/Downloads/insx-seeder in local