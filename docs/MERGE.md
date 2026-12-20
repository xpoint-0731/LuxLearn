# v0.5 合流清单
基线 f8edd49；第二来源为组员提供的 srcpkg，首页 SHA256 2e812ab170df6128b73340590e084811df8acde885fe22e62ab0c7586c301786。

## 接口

仓库独有：`get /api/me/{uid}/study-light`

组员独有：`get /api/ai/settings`、`get /api/materials`、`post /api/ai/chat_ds`、`post /api/ai/polish`、`post /api/materials`、`post /api/materials/ask`、`post /api/materials/classify`、`post /api/materials/quiz`、`post /api/materials/{mid}/delete`

共有：`get /`、`get /api/ai/daily`、`get /api/ai/mastery-graph`、`get /api/ai/stats`、`get /api/ai/status`、`get /api/ai/tutor/tasks`、`get /api/ai/wrongbook`、`get /api/groups`、`get /api/groups/{gid}/notes`、`get /api/hot-notes`、`get /api/me/{uid}`、`get /api/msg/inbox/{uid}`、`get /api/msg/{uid}/{peer}`、`get /api/notes`、`get /api/plans/{uid}`、`get /api/reports`、`get /api/shop/goods`、`get /api/users`、`get /dl/{fname}`、`get /up/{name}`、`post /api/ai/chat`、`post /api/ai/quiz/generate`、`post /api/ai/quiz/grade`、`post /api/ai/quiz/redo`、`post /api/ai/solve`、`post /api/ai/tutor/claim`、`post /api/ai/wrongbook/clear`、`post /api/auth/bind`、`post /api/auth/code`、`post /api/auth/login`、`post /api/auth/merge`、`post /api/auth/pwd`、`post /api/auth/register`、`post /api/auth/reset`、`post /api/block`、`post /api/groups`、`post /api/groups/{gid}/checkin`、`post /api/groups/{gid}/join`、`post /api/groups/{gid}/leave`、`post /api/me/{uid}/nick`、`post /api/me/{uid}/withdraw`、`post /api/msg`、`post /api/notes`、`post /api/notes/{note_id}/admin-delete`、`post /api/notes/{note_id}/buy`、`post /api/notes/{note_id}/delete`、`post /api/notes/{note_id}/view`、`post /api/plan`、`post /api/plan/{pid}/checkin`、`post /api/report`、`post /api/shop/redeem`、`post /api/swap`、`post /api/swap/{swap_id}/accept`、`post /api/swap/{swap_id}/reject`、`post /api/transactions/{tid}/cancel`、`post /api/transactions/{tid}/pay`、`post /api/unblock`、`post /api/upload`

## 页面

仓库独有：无

组员独有：无

共有：`page-chat`、`page-detail`、`page-groups`、`page-home`、`page-library`、`page-me`、`page-msg`、`page-practice`、`page-publish`、`page-settings`、`page-shop`、`page-shop-detail`、`page-tutor`、`page-users`、`page-workspace`

## 前端函数

仓库独有：`chooseAnotherNote`、`quizOrigin`

组员独有：`aiAnalyzeNote`、`chatIntroMsg`、`chatKey`、`closeChat`、`dateStr`、`el`、`loadChat`、`openChat`、`pickMaterial`、`renderChat`、`renderMaterials`、`saveChat`、`sendChat`

共有：`_lgAfterLogin`、`acceptSwap`、`adminDel`、`api`、`applyTheme`、`buy`、`callAI`、`cancelTx`、`changeNick`、`changeWithMotion`、`clearWrong`、`closeDialog`、`commit`、`compactMobilePublish`、`contactAuthor`、`debouncedHome`、`defaultView`、`delNote`、`doCheckin`、`doLogin`、`doPwdLogin`、`doReset`、`doSwap`、`drawStudyLight`、`endMobilePublishDrag`、`ensureLogin`、`esc`、`finish`、`finishVisualChange`、`genQuiz`、`getNick`、`getUid`、`goDetail`、`goTab`、`groupCard`、`groupCheckin`、`groupJoin`、`groupLeave`、`groupNotes`、`groupPath`、`hidePracticeSession`、`isSignedIn`、`keepOverlayFocus`、`learningButton`、`learningElement`、`lgRecDone`、`lgSwitch`、`lgTip`、`lgTip2`、`lgTipPh`、`loadAiCfg`、`loadGroups`、`loadP2P`、`loadStudyLight`、`loadTutor`、`loadWrongBook`、`makeCell`、`makePlan`、`mobilePublishBounds`、`openCreateGroup`、`openP2P`、`openReport`、`openTx`、`openUserNote`、`openView`、`paySplit`、`payTx`、`planCheckin`、`planFind`、`planGuide`、`planItem`、`planStep`、`positionMobilePublish`、`practiceScroll`、`prepareMarketHighlights`、`questionInfo`、`readRoute`、`receiveGoods`、`redoWrong`、`refreshBadge`、`refreshMeThen`、`rejectSwap`、`rememberMarketNoteOptions`、`renderAdmin`、`renderHome`、`renderImgs`、`renderMe`、`renderMobileFilterFields`、`renderMsgPage`、`renderMsgTip`、`renderOrders`、`renderQuestion`、`renderQuizResult`、`renderShop`、`renderTutor`、`renderUsers`、`renderWeak`、`renderWrongBook`、`requestQuiz`、`requireAccount`、`reviewStudyCheckin`、`sendLoginCode`、`sendP2P`、`setCheckinBusy`、`setNick`、`setOverlay`、`setQuizBusy`、`setType`、`shopBalance`、`shopBuy`、`shopDetail`、`shopPoints`、`showDialog`、`showPage`、`showTool`、`startSwap`、`studyPost`、`subjIcon`、`subjThumb`、`submitGroupCheckin`、`submitNote`、`submitQuiz`、`switchIdentity`、`syncMobileFilterTags`、`toast`、`toggleBlock`、`txFind`、`txItem`、`txRoleTag`、`txStatusTag`、`uiIcon`、`updateAccountLabel`、`updateFee`、`updateMobileBadge`、`updateMobileFilters`、`updateMobileKeyboard`、`updateMobileView`、`updatePay`、`updateView`、`uploadImg`、`userOps`、`viewNoteTx`、`viewPlan`、`viewUserNotes`、`withdraw`

## 数据集合

仓库独有：`practiceTexts`

组员独有：`materials`

共有：`accounts`、`aiStats`、`groups`、`msgs`、`notes`、`phones`、`plans`、`quizzes`、`reports`、`sms_codes`、`swaps`、`transactions`、`users`、`wrongbook`

math_kernel.py AST 一致：True

ai_guard.py AST 一致：False

启动：保留仓库 start.py + main.py（Windows / Linux），替代包内启动.sh。前端保留分文件架构；移植资料、聊天与订单业务，不复制单页注入补丁。数据只从外部副本导入。
