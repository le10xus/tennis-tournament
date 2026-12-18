import { Link } from 'react-router-dom'
import type { Match } from '../../types'
import './TournamentScheduleBoard.css'

function dayKeyOf(value: string) {
  const date = new Date(value)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function dayTitle(key: string) {
  if (!key) return 'Без даты'
  const [year, month, day] = key.split('-').map(Number)
  const text = new Date(year, month - 1, day).toLocaleDateString('ru-RU', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
  return text.charAt(0).toUpperCase() + text.slice(1)
}

function timeLabel(value: string | null) {
  if (!value) return '—'
  return new Date(value).toLocaleTimeString('ru-RU', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function side1Label(match: Match, isDoubles: boolean) {
  if (isDoubles && match.player1_detail && match.pair1_player2_detail) {
    return `${match.player1_detail.last_name} / ${match.pair1_player2_detail.last_name}`
  }
  return match.player1_detail?.last_name ?? 'TBD'
}

function side2Label(match: Match, isDoubles: boolean) {
  if (isDoubles && match.player2_detail && match.pair2_player2_detail) {
    return `${match.player2_detail.last_name} / ${match.pair2_player2_detail.last_name}`
  }
  return match.player2_detail?.last_name ?? 'TBD'
}

function ScheduleCard({
  match, isDoubles,
}: {
  match: Match
  isDoubles: boolean
}) {
  const side1 = side1Label(match, isDoubles)
  const side2 = side2Label(match, isDoubles)
  const winnerSide = match.winner
    ? (match.winner === match.player1 ? 1 : match.winner === match.player2 ? 2 : 0)
    : 0
  return (
    <Link to={`/matches/${match.id}`} className="schedule-cell">
      <span className="schedule-cell__pairs">
        <span className={winnerSide === 1 ? 'schedule-cell__win' : ''}>{side1}</span>
        <span className="schedule-cell__vs">—</span>
        <span className={winnerSide === 2 ? 'schedule-cell__win' : ''}>{side2}</span>
      </span>
      <span className="schedule-cell__meta">
        R{match.round_number}
        {match.score ? ` · ${match.score}` : ''}
      </span>
    </Link>
  )
}

export function TournamentScheduleBoard({
  matches, isDoubles,
}: {
  matches: Match[]
  isDoubles: boolean
}) {
  const scheduled = matches
    .filter(match => !match.is_historical && match.scheduled_at)
    .sort((a, b) => (
      new Date(a.scheduled_at!).getTime() - new Date(b.scheduled_at!).getTime()
    ))

  const unscheduled = matches
    .filter(match => (
      !match.is_historical
      && !match.scheduled_at
      && match.status !== 'finished'
      && match.status !== 'walkover'
    ))
    .sort((a, b) => (
      a.round_number - b.round_number
      || a.slot_index - b.slot_index
    ))

  const grouped = new Map<string, Match[]>()
  scheduled.forEach(match => {
    const key = dayKeyOf(match.scheduled_at!)
    const list = grouped.get(key) ?? []
    list.push(match)
    grouped.set(key, list)
  })

  const days = [...grouped.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([key, dayMatches]) => {
      const courts = [...new Set(dayMatches.map(match => match.court ?? 0))]
        .sort((a, b) => a - b)
      const times = [...new Set(dayMatches.map(match => match.scheduled_at ?? ''))]
        .sort((a, b) => {
          if (a === '') return 1
          if (b === '') return -1
          return a.localeCompare(b)
        })
      const cells = new Map<string, Match[]>()
      dayMatches.forEach(match => {
        const cellKey = `${match.scheduled_at ?? ''}|${match.court ?? 0}`
        const list = cells.get(cellKey) ?? []
        list.push(match)
        cells.set(cellKey, list)
      })
      return { key, title: dayTitle(key), courts, times, cells, matches: dayMatches }
    })

  if (days.length === 0 && unscheduled.length === 0) {
    return <p className="state-msg">Матчей пока нет.</p>
  }

  return (
    <div className="schedule-board">
      {days.map(day => (
        <div className="schedule-day" key={day.key}>
          <h3 className="schedule-day__title">
            {day.title}
            <span className="section-count">{day.matches.length}</span>
          </h3>
          <div className="table-wrap">
            <table className="table schedule-table">
              <thead>
                <tr>
                  <th className="col-num">Время</th>
                  {day.courts.map(court => (
                    <th key={court}>{court ? `Корт ${court}` : 'Без корта'}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {day.times.map(time => (
                  <tr key={time || 'none'}>
                    <td className="col-num col-secondary">
                      {time ? timeLabel(time) : '—'}
                    </td>
                    {day.courts.map(court => (
                      <td key={court}>
                        {(day.cells.get(`${time}|${court}`) ?? []).map(match => (
                          <ScheduleCard
                            key={match.id}
                            match={match}
                            isDoubles={isDoubles}
                          />
                        ))}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}

      {unscheduled.length > 0 && (
        <div className="schedule-day schedule-day--unscheduled">
          <h3 className="schedule-day__title">
            Ещё не в расписании
            <span className="section-count">{unscheduled.length}</span>
          </h3>
          <div className="table-wrap">
            <table className="table schedule-table">
              <thead>
                <tr>
                  <th className="col-num">Время</th>
                  <th>Без корта</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="col-num col-secondary">—</td>
                  <td>
                    {unscheduled.map(match => (
                      <ScheduleCard
                        key={match.id}
                        match={match}
                        isDoubles={isDoubles}
                      />
                    ))}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
