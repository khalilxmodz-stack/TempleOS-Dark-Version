#help_index "Debugging/EdLite;Compiler/Syntax Highlighting"

#define EDLITE_COLOR_NORMAL WHITE
#define EDLITE_COLOR_KEYWORD PURPLE
#define EDLITE_COLOR_TYPE CYAN
#define EDLITE_COLOR_STRING YELLOW
#define EDLITE_COLOR_CHAR LTGREEN
#define EDLITE_COLOR_NUMBER LTCYAN
#define EDLITE_COLOR_COMMENT DKGRAY
#define EDLITE_COLOR_DIRECTIVE BROWN
#define EDLITE_COLOR_OPERATOR LTPURPLE

Bool EdLiteIdentStart(I64 ch)
{
  return 'A'<=ch<='Z' || 'a'<=ch<='z' || ch=='_';
}

Bool EdLiteIdentChar(I64 ch)
{
  return EdLiteIdentStart(ch) || '0'<=ch<='9';
}

I64 EdLiteWordColor(U8 *line,I64 start,I64 end)
{
  U8 word[48];
  I64 len=end-start;
  if (len>=sizeof(word))
    return EDLITE_COLOR_TYPE;
  MemCpy(word,line+start,len);
  word[len]=0;

  if (StrCmp(word,"if")==0 || StrCmp(word,"else")==0 ||
        StrCmp(word,"while")==0 || StrCmp(word,"do")==0 ||
        StrCmp(word,"for")==0 || StrCmp(word,"switch")==0 ||
        StrCmp(word,"case")==0 || StrCmp(word,"default")==0 ||
        StrCmp(word,"try")==0 || StrCmp(word,"catch")==0 ||
        StrCmp(word,"throw")==0 || StrCmp(word,"return")==0 ||
        StrCmp(word,"break")==0 || StrCmp(word,"continue")==0 ||
        StrCmp(word,"goto")==0 || StrCmp(word,"sizeof")==0 ||
        StrCmp(word,"class")==0 || StrCmp(word,"union")==0 ||
        StrCmp(word,"struct")==0 || StrCmp(word,"public")==0 ||
        StrCmp(word,"extern")==0 || StrCmp(word,"interrupt")==0 ||
        StrCmp(word,"asm")==0 || StrCmp(word,"no_warn")==0 ||
        StrCmp(word,"lock")==0 || StrCmp(word,"static")==0)
    return EDLITE_COLOR_KEYWORD;

  if (StrCmp(word,"U0")==0 || StrCmp(word,"I8")==0 ||
        StrCmp(word,"U8")==0 || StrCmp(word,"I16")==0 ||
        StrCmp(word,"U16")==0 || StrCmp(word,"I32")==0 ||
        StrCmp(word,"U32")==0 || StrCmp(word,"I64")==0 ||
        StrCmp(word,"U64")==0 || StrCmp(word,"F64")==0 ||
        StrCmp(word,"Bool")==0 || StrCmp(word,"CD3")==0 ||
        StrCmp(word,"CD2")==0 || StrCmp(word,"U16i")==0 ||
        StrCmp(word,"U32i")==0 || StrCmp(word,"I64i")==0)
    return EDLITE_COLOR_TYPE;
  return EDLITE_COLOR_NORMAL;
}

I64 EdLiteLexStateUpdate(U8 *line,I64 state)
{//Get block-comment state at the start of a line.
  I64 i=0,ch,quote,escaped;
  while (ch=line[i]) {
    if (state) {
      if (ch=='*' && line[i+1]=='/') {
        state=FALSE;
        i+=2;
      } else
        i++;
    } else if (ch=='/' && line[i+1]=='/')
      break;
    else if (ch=='/' && line[i+1]=='*') {
      state=TRUE;
      i+=2;
    } else if (ch==34 || ch==39) {
      quote=ch;
      escaped=FALSE;
      i++;
      while (line[i]) {
        ch=line[i++];
        if (ch==92 && !escaped)
          escaped=TRUE;
        else {
          if (ch==quote && !escaped)
            break;
          escaped=FALSE;
        }
      }
    } else
      i++;
  }
  return state;
}

U0 EdLiteRenderChar(I64 ch,I64 color,I64 *display_col,
        I64 line_start_col,I64 *last_visible)
{
  I64 next_col;
  if (ch=='\t')
    next_col=(*display_col+8)&~7;
  else
    next_col=*display_col+1;
  if (line_start_col<=*display_col<line_start_col+text.cols) {
    Fs->text_attr=BLACK<<4+color;
    RawPutChar(ch);
    *last_visible=next_col-line_start_col;
  }
  *display_col=next_col;
}

U0 EdLiteRenderLine(U8 *line,I64 line_start_col,I64 *block_comment,
        I64 *last_visible)
{
  I64 i=0,j,end,len=StrLen(line),ch,color,quote,escaped,display_col=0;
  I64 first_non_space=0;
  Bool directive=FALSE;
  *last_visible=0;
  while (line[first_non_space]==' ' || line[first_non_space]=='\t')
    first_non_space++;

  while (i<len) {
    ch=line[i];
    color=EDLITE_COLOR_NORMAL;
    end=i+1;
    if (*block_comment) {
      color=EDLITE_COLOR_COMMENT;
      if (ch=='*' && line[i+1]=='/') {
        end=i+2;
        *block_comment=FALSE;
      }
    } else if (ch=='/' && line[i+1]=='/') {
      color=EDLITE_COLOR_COMMENT;
      end=len;
    } else if (ch=='/' && line[i+1]=='*') {
      color=EDLITE_COLOR_COMMENT;
      end=i+2;
      *block_comment=TRUE;
    } else if (ch==34 || ch==39) {
      quote=ch;
      color=quote==34 ? EDLITE_COLOR_STRING : EDLITE_COLOR_CHAR;
      end=i+1;
      escaped=FALSE;
      while (end<len) {
        ch=line[end++];
        if (ch==92 && !escaped)
          escaped=TRUE;
        else {
          if (ch==quote && !escaped)
            break;
          escaped=FALSE;
        }
      }
    } else if (EdLiteIdentStart(ch)) {
      end=i+1;
      while (end<len && EdLiteIdentChar(line[end]))
        end++;
      color=directive ? EDLITE_COLOR_DIRECTIVE :
            EdLiteWordColor(line,i,end);
      directive=FALSE;
    } else if ('0'<=ch<='9') {
      end=i+1;
      while (end<len && (EdLiteIdentChar(line[end]) ||
            line[end]=='.'))
        end++;
      color=EDLITE_COLOR_NUMBER;
    } else if (ch=='#' && i==first_non_space) {
      color=EDLITE_COLOR_DIRECTIVE;
      directive=TRUE;
    } else if (ch=='=' || ch=='+' || ch=='-' || ch=='*' ||
          ch=='%' || ch=='<' || ch=='>' || ch=='!' ||
          ch=='&' || ch=='|' || ch=='^' || ch=='~' ||
          ch=='?' || ch==':')
      color=EDLITE_COLOR_OPERATOR;

    for (j=i;j<end;j++)
      EdLiteRenderChar(line[j],color,&display_col,line_start_col,last_visible);
    i=end;
  }
  Fs->text_attr=BLACK<<4+WHITE;
}
