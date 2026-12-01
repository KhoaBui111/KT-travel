import React, { useState } from 'react';
import { FaStar, FaRegStar, FaStarHalfAlt } from 'react-icons/fa';

/**
 * StarRating - hiện số sao (value = 4.3 -> 4 sao rưỡi) hoặc cho chọn sao (truyền onChange).
 *   <StarRating value={4.3} />                    chỉ xem
 *   <StarRating value={sao} onChange={setSao} />  chọn 1..5 sao
 */
const StarRating = ({ value = 0, onChange, size = 18 }) => {
  const [hover, setHover] = useState(0);
  const hien = hover || value;
  return (
    <span style={{ display: 'inline-flex', gap: 2, color: '#F5A623', verticalAlign: 'middle' }}>
      {[1, 2, 3, 4, 5].map((i) => {
        const Icon = hien >= i ? FaStar : hien >= i - 0.5 ? FaStarHalfAlt : FaRegStar;
        return onChange ? (
          <button
            key={i}
            type="button"
            aria-label={`${i} sao`}
            onClick={() => onChange(i)}
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(0)}
            style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', color: 'inherit' }}
          >
            <Icon size={size} />
          </button>
        ) : (
          <Icon key={i} size={size} />
        );
      })}
    </span>
  );
};

export default StarRating;
