import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "야간 기차 여행 일지 사이트",
  description: "야간 기차 여행과 차창 풍경을 공유하고, 노선 이름으로 일지를 검색할 수 있다. 회원가입과 로그인으로 나만의 여행 일지를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
